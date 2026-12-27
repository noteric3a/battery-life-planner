"""Live signal paths inside the mounted gate trainers."""

from functools import lru_cache
from itertools import combinations

import pygame as pg

from battery_quest.common.board_text import show
from battery_quest.common.console import MINT, WHITE, font
from battery_quest.common.wiring import normalized_wire
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center, wrap
from battery_quest.island.island_circuit import PROGRAM_RULES
from battery_quest.island.island_flow import PART_TIME, signal_chain
from battery_quest.island.island_nano import NANO, power_status
from battery_quest.island.island_parts import CHIP_COLORS, DARK, ENABLED, SHINE, chip_label, lettering, stamp, symbol
from battery_quest.island.island_pulse import CLOCK_CAPTURE, CLOCK_RISE, along, arc_lengths, clock_wave, paused_wave
from battery_quest.planner.breadboard import BOARDS

HIGH, LOW, UNKNOWN = "#ffdc6b", "#67ddff", "#92a3bd"
TRACE = {1: HIGH, 0: LOW, None: UNKNOWN}
CASE_TRACE = "#ff845d"
GAP = "#ffab84"
PERIOD = 2.1
CHIP_TIME = 1.25
PANEL = pg.Rect(940, 16, 322, 276)

# Each line is a series path. Separate lines are in parallel. A switch closes
# when its input has the indicated bit. This is a teaching model, not a die layout.
SWITCHES = {
    "AND": (((0, 1), (1, 1)),),
    "OR": (((0, 1),), ((1, 1),)),
    "XOR": (((0, 1), (1, 0)), ((0, 0), (1, 1))),
    "NAND": (((0, 0),), ((1, 0),)),
    "NOR": (((0, 0), (1, 0)),),
}
RULES = {
    "AND": "Both inputs must be 1.",
    "OR": "At least one input must be 1.",
    "XOR": "Exactly one input must be 1.",
    "NAND": "At least one input must be 0.",
    "NOR": "Both inputs must be 0.",
}


def gate_values(g, module):
    """Read the actual terminals. A disconnected supply cannot drive an output."""
    levels = g.live.levels if g.live else {}
    values = tuple(levels.get(p) for p in module.pins)
    nodes = g.circuit.nodes
    rails = (("V", "+"), ("G", "-")) if module.is_controller else module.supply
    supply = tuple(
        not g.circuit.short and (levels.get(pin) == 0 if pin == module.enable else nodes.get(pin) == nodes[rail])
        for pin, rail in rails
    )
    if not all(supply):
        values = (*values[:-1], None)
    return values, supply


def open_gate_rails(module, supply):
    """List the fixed supply pads that lack their rail. NOT's EN is a signal."""
    return tuple((pin, rail) for (pin, rail), ok in zip(module.supply, supply)
                 if not ok and pin != module.enable)


def rail_caption(pin, rail):
    """Pair a gate terminal with the voltage printed on the breadboard."""
    return f"{pin.replace('-', '−')} to {'5 V' if rail == '+' else '0 V'}"


@lru_cache(maxsize=24)
def gate_feed_warning(circuit, evaluate, missing, *, action="adding power"):
    """Check enough of the proposed feed to catch a dormant output or bare lamp."""
    if not missing:
        return
    protect = f"Protect the lamp with a resistor before {action}."
    if circuit.bare_leds:
        return protect
    for pin, _ in missing:
        if warning := circuit.supply_caution(circuit.pins[pin]):
            return warning.message
    leads = tuple(normalized_wire(circuit.pins[pin], circuit.pins[rail]) for pin, rail in missing)
    # Either lead can also power another part on the same breadboard strip.
    for count in range(1, len(leads) + 1):
        for add in combinations(leads, count):
            trial = evaluate((*circuit.wires, *add))
            if trial.short:
                return f"{action[0].upper() + action[1:]} would join conflicting sources. Separate them first."
            if trial.bare_leds:
                return protect


def gate_buttons(g):
    """Use the same input order as the board controls. Stored bits change only on Tick."""
    return tuple(pin for pin in g.bits if pin in g.pins and not pin.startswith("Q"))


def layer_age(g, chain, output):
    """The stored bits leave Q first. Parallel gates can then run together."""
    age = g.now - g.signal_at
    if getattr(g, "tick_pulse_at", None) is not None:
        age -= CLOCK_CAPTURE
    if output not in chain.layers:
        return age % PERIOD if age >= 0 else None
    age -= chain.layers[output] * PERIOD
    # Long custom builds can have more than one ripple in flight, three stages apart.
    return age % (PERIOD * min(3, chain.steps)) if age >= 0 else None


def capture_phase(age):
    """D can change immediately after the edge. Only the captured Q travels out."""
    if age is not None and 0 <= age < CLOCK_CAPTURE:
        return .56 + .44 * age / CLOCK_CAPTURE


def gate_phase(g, module):
    """Trace a combinational gate slowly and sample memory only on a clock edge."""
    if g.c.reduced_motion:
        return None
    if module.label == "D flip-flop":
        when = g.tick_pulse_at
        return capture_phase(g.time - when if when is not None else None)
    if g.mode == "flow":
        power = "V" if module.is_controller else module.power
        stage = g.flow.parts.get((power, module.pins[-1]))
        if stage is None:
            return None
        return (g.flow_phase - stage + PART_TIME) / PART_TIME
    if g.inspected_gate is not None:
        if module != g.level.modules[g.inspected_gate]:
            return None
        return ((g.now - max(g.signal_at, g.inspect_since)) % PERIOD) / PERIOD
    output = module.pins[-1]
    chain = signal_chain(g.circuit)
    age = layer_age(g, chain, output)
    duration = CHIP_TIME if output in chain.layers else PERIOD
    return age / duration if age is not None and age <= duration else None


def signal_nodes(circuit, pin):
    """Follow an input back through any series resistors without lighting the supply rails."""
    nodes = circuit.nodes
    node = nodes[pin]
    traced = {node}
    if path := circuit.resistive_inputs.get(node):
        traced.update(nodes[entry] for entry, _ in path.resistors)
    return traced - {nodes["+"], nodes["-"]}


def signal_inks(g):
    """Trace a selected test contact or an inspected gate, leaving both rails alone."""
    if g.mode == "play" and g.alert and g.indication and g.marked_case:
        # A hypothetical Q can differ from the live chip. Show the connection
        # in the fault ring's color without claiming the tested bit is live.
        signals = ((g.marked_case.pin, CASE_TRACE),)
    elif g.inspected_gate is not None:
        module = g.level.modules[g.inspected_gate]
        values, _ = gate_values(g, module)
        signals = ((pin, TRACE[bit]) for pin, bit in zip(module.pins, values, strict=True) if bit is not None)
    else:
        return {}
    return {node: ink for pin, ink in signals for node in signal_nodes(g.circuit, pin)}


def signal_markers(g):
    """Send a bit along the actual jumpers between chips, never while placing a wire."""
    if g.c.reduced_motion or not g.can_inspect or g.inspected_gate is not None:
        return {}
    chain = signal_chain(g.circuit)
    marks = {}
    for wire, (output, source, hop, span) in chain.wires.items():
        age = layer_age(g, chain, output)
        if age is None or age < CHIP_TIME:
            continue
        progress = span * (age - CHIP_TIME) / (PERIOD - CHIP_TIME) - hop
        outward = source == wire[0]
        if wire[0][1] != wire[1][1]:
            outward = source[1] == g.page
            progress = 2 * progress - int(not outward)
        bit = g.live.levels.get(output)
        if 0 <= progress <= 1 and bit is not None:
            marks[wire] = bit, progress if outward else 1 - progress
    return marks


def moving_bit(screen, path, bit, phase, *, inset=0, stop=0, size=3):
    """Use a bright center for 1 and a hollow center for 0, matching the chip traces."""
    lengths = arc_lengths(path)
    distance = inset + phase * (lengths[-1] - inset - stop)
    x, y = along(path, lengths, min(distance, lengths[-1]))[1]
    for r, ink in ((size, DARK), (size - 1, TRACE[bit]), (size - 2, SHINE if bit else DARK)):
        screen.fill(ink, (x - r, y - r, 2 * r + 1, 2 * r + 1))


def bit_badge(face, point, value, output):
    """Small saved bit in the practice and inspection diagrams."""
    x, y = point
    color = TRACE[value]
    box = pg.Rect(x - 6, y - 7, 13, 15)
    face.fill(DARK, box)
    pg.draw.rect(face, color, box, 0 if output and value is not None else 1)
    ink = DARK if output and value is not None else color
    lettering(face, "?" if value is None else str(int(value)), (x, y), ink, 6)


@lru_cache(maxsize=24)
def bit_ink(value, ink, width, height):
    """Use the same three-column pixel digits on the bit windows and memory cell."""
    glyph = pg.Surface((3, 5), pg.SRCALPHA)
    stamp(glyph, "?" if value is None else str(int(value)), 0, 0, ink)
    return pg.transform.scale(glyph, (width, height))


def signal_window(face, center, bit, output, *, width=17, compact=False):
    """Outline inputs, fill driven outputs and keep an unknown pin distinct from zero."""
    window = pg.Rect(0, 0, width, 13 if compact else 19)
    window.center = center
    ink = SHINE if bit is None else TRACE[bit]
    filled = output and bit is not None
    face.fill(DARK, window)
    pg.draw.rect(face, ink, window, 0 if filled else 1)
    glyph = bit_ink(bit, DARK if filled else ink, 12, 10 if compact else 15)
    face.blit(glyph, glyph.get_rect(center=center))


def clock_mark(g, module, rect):
    """Show each chip's own change in its upper-left status space."""
    if g.mode != "play":
        return
    paused = g.blocked_tick_at is not None
    when = g.blocked_tick_at if paused else g.tick_at
    if when is None:
        return
    screen = g.c.screen
    settled = g.c.reduced_motion or (not paused and g.tick_pulse_at is None)
    phase = 1 if settled else min(1, max(0, (g.time - when) / .23))
    # The 28px case has eight rows above the D window. Keep the clock cue inside them.
    compact = rect.height < 40
    x, y = rect.left + 7, rect.top + (4 if compact else 8)
    radius = 3 if compact else 4
    if paused:
        # A missing D stops the whole pair, including a chip with a valid input.
        gap = 3 + round(3 * (1 - phase))
        for dx in (-gap, gap):
            screen.fill(CASE_TRACE, (x + dx - 1, y - radius, 3, 2 * radius))
        return
    pin = module.pins[-1]
    value = g.bits[pin]
    previous = (g.tick_from >> int(pin[1:])) & 1
    if previous == value:
        half = 1 + round(4 * phase)
        for dy in (-3, 1):
            screen.fill(TRACE[value], (x - half, y + dy, half * 2 + 1, 2))
    else:
        direction = -1 if value else 1
        if not compact:
            y -= direction * round(2 * (1 - phase))
        screen.fill(TRACE[value], (x - 1, y - radius, 3, 2 * radius + 1))
        for j in range(4):
            screen.fill(TRACE[value], (x - j - 1, y + direction * (radius - j), 2 * j + 3, 1))


def mounted_cell(face, middle, left, right, values, saved, phase):
    """Keep the stored bit visible even if a short leaves the Q pin unreadable."""
    x, y = middle
    d, q = values
    # On the shortest case the first twelve rows are reserved for the DFF label.
    h = min(10, y - 12)
    box = pg.Rect(x - 13, y - h, 27, 2 * h + 1)
    rim = CLOCK_RISE if phase is not None else CHIP_COLORS["DFF"]
    face.fill(DARK, box)
    pg.draw.rect(face, rim, box, 2 if h == 10 else 1)
    pg.draw.line(face, TRACE[d], left, (box.left - 1, y), 2)
    pg.draw.line(face, TRACE[q], (box.right, y), right, 2)
    glyph = bit_ink(saved, TRACE[saved], 9, min(15, box.h - 4))
    face.blit(glyph, glyph.get_rect(center=(x + 6, y)))

    # The clock has its own step and triangle, separate from the signal path.
    cx, bottom = x - 6, y + h
    pg.draw.lines(face, rim, False, ((cx - 3, bottom), (cx, bottom - 3), (cx + 3, bottom)), 1)
    step = ((cx - 4, y + 2), (cx, y + 2), (cx, y - 4), (cx + 4, y - 4))
    pg.draw.lines(face, "#94aaca" if phase is None else rim, False, step, 2)
    if phase is None:
        return
    # Feedback can already have changed D. Light the rising edge, then send Q only.
    if phase < .73:
        rise = round(6 * (phase - .56) / .17)
        face.fill(SHINE, (cx - 1, y + 1 - rise, 3, 3))
    elif q is not None:
        head = box.right + 1 + round(3 * (phase - .73) / .27)
        face.fill(TRACE[q], (head - 1, y - 2, 3, 5))
        face.fill(SHINE if q else DARK, (head, y - 1, 1, 3))


def storage_cell(screen, middle, left, right, values, phase, *, large=False, mounted=False, inspector=False,
                 saved=None):
    """D stops at the sampling edge. The value traveling out of the cell is the captured Q."""
    incoming, stored = values
    # A wiring conflict can invalidate the output lead without erasing the register.
    if saved is None:
        saved = stored
    if mounted:
        mounted_cell(screen, middle, left, right, values, saved, phase)
        return
    x, y = middle
    if inspector:
        w, h, depth = 32, 19, 6
    else:
        w, h, depth = (26, 18, 6) if large else (11, 9, 3)
    stroke = 3 if large else 2
    tint = CLOCK_RISE if phase is not None else CHIP_COLORS["DFF"]
    box = pg.Rect(x - w, y - h, w * 2 + 1, h * 2 + 1)
    screen.fill(DARK, box)
    pg.draw.rect(screen, tint, box, stroke)
    # D enters from the side. The clock has a separate rising-edge triangle below it.
    rise = x - (18 if large else 7)
    bottom = y + h
    pg.draw.lines(screen, tint, False, ((rise - depth, bottom), (rise, bottom - depth), (rise + depth, bottom)), stroke)
    pg.draw.lines(screen, TRACE[incoming], False, (left, (left[0], y), (box.left - 1, y)), stroke)
    out = ((x + w + 2, y), (right[0], y), right)
    pg.draw.lines(screen, TRACE[stored], False, out, stroke)
    if inspector:
        # Keep the clock step inside the latch and separate from either data trace.
        start = box.left + 6
        span, lift = 7, 7
        edge = ((start, y + lift), (start + span, y + lift),
                (start + span, y - lift), (start + 2 * span, y - lift))
        pg.draw.lines(screen, tint if phase is not None else "#7998bd", False, edge, 2)
        if phase is not None and phase < .73:
            screen.fill(SHINE, (start + span - 2, y - lift - 2, 5, 5))
    if large:
        pg.draw.line(screen, tint, (rise, bottom), (rise, bottom + 6), stroke)
        plate = pg.Surface((15, 17))
        plate.fill(DARK)
        bit_badge(plate, (7, 8), saved, True)
        screen.blit(pg.transform.scale_by(plate, 2), (x - 3 if inspector else x - 10, y - 17))
    else:
        bit_badge(screen, (x + 3, y), saved, True)
    if phase is not None and stored is not None:
        moving_bit(screen, out, stored, (phase - .56) / .44, size=5 if large else 3, stop=0 if large else 4)


def power_badge(g, pin, point):
    """Show a check, a question or a fault above the actual V or G socket."""
    status = power_status(g.circuit, pin)
    screen = g.c.screen
    x, y = point[0], point[1] - 28
    box = pg.Rect(x - 23, y - 12, 46, 24)
    good = status in ("5 V", "0 V")
    color = MINT if good else GAP if status in ("Wrong", "Conflict") else HIGH
    pg.draw.rect(screen, DARK, box, border_radius=4)
    pg.draw.rect(screen, color, box, 2, border_radius=4)
    center(g.c, pin, (x - 10, y), 18, SHINE, True)
    if good:
        pg.draw.lines(screen, color, False, ((x + 2, y), (x + 7, y + 5), (x + 16, y - 5)), 4)
    elif status == "Wrong":
        for dy in (-6, 6):
            pg.draw.line(screen, color, (x + 3, y + dy), (x + 15, y - dy), 4)
    else:
        center(g.c, "!" if status == "Conflict" else "?", (x + 10, y), 18, color, True)


@lru_cache(maxsize=9)
def nano_signal(pin, value):
    """Stack the alias and the live bit within one 25-pixel header pitch."""
    tile = pg.Surface((21, 41))
    tile.fill(DARK)
    ink = TRACE[value] if value is not None else SHINE
    output = pin == "E" and value is not None
    pg.draw.rect(tile, ink, (0, 20, 21, 21), 0 if output else 2)
    glyph = pg.Surface((3, 5), pg.SRCALPHA)
    stamp(glyph, pin, 0, 0)
    tile.blit(pg.transform.scale_by(glyph, 3), (6, 2))
    tile.blit(bit_ink(value, DARK if output else ink, 12, 15), (5, 23))
    return tile


def draw_controller(g, module, rect, contacts):
    """Follow D2 and D3 through the Nano program to D4, below the real header pads."""
    face = g.c.screen.subsurface(rect)
    values, supply = gate_values(g, module)
    bits = dict(zip(module.pins, values, strict=True))
    xs = {pin: x - rect.x for pin, (x, _) in zip(module.pins, contacts, strict=True)}
    fault = g.circuit.controller_fault
    if g.circuit.short:
        rule = "Conflict"
    elif fault and g.circuit.wrong_feed(*fault):
        rule = f"Wrong {fault[0]} wire"
    elif not any(supply):
        rule = "No power"
    elif fault:
        rule = f"Check {fault[0]}"
    elif module.op == "MASK":
        rule = "E = I AND NOT J"
    else:
        program = g.circuit.program if g.level.programmable else "Copy"
        rule = PROGRAM_RULES[program]
    tint = MINT if all(supply) else GAP
    plate = pg.Rect(45, 19, 174, 25)
    face.fill(DARK, plate)
    pg.draw.rect(face, tint, plate, 2)
    size = 21 if font(21).size(rule)[0] <= plate.w - 10 else 18
    center(g.c, rule, (rect.x + plate.centerx, rect.y + plate.centery), size, SHINE)

    # Leave the reset switch and both power pads clear. The input paths end at
    # separate processor pins, and the output path runs in the other direction.
    # Replace the workbench's serial activity indicators with live GPIO traces.
    face.fill(BOARDS[NANO]["color"], (274, 27, 33, 110))
    phase = gate_phase(g, module)
    if phase is not None and 0 <= phase <= 1 and bits["E"] is not None:
        # The highlight crosses the program as the input reaches the processor.
        face.fill(SHINE, (plate.x + round(phase * (plate.w - 20)), plate.bottom - 2, 20, 2))
        if .43 <= phase <= .58:
            pg.draw.lines(face, TRACE[bits["E"]], True, ((158, 47), (196, 85), (158, 123), (120, 85)), 3)
    paths = {
        "I": ((xs["I"], 56), (xs["I"], 92), (266, 114), (204, 114), (183, 93)),
        "E": ((181, 72), (192, 61), (xs["E"], 61)),
    }
    if "J" in xs:
        paths["J"] = ((xs["J"], 56), (xs["J"], 94), (251, 106), (202, 106), (185, 89))
    for pin, path in paths.items():
        value = bits[pin]
        output = pin == "E"
        for width, color in ((5, DARK), (2, TRACE[value])):
            pg.draw.lines(face, color, False, path, width)
        arrow = ((207, 54), (214, 61), (207, 68)) if output else (
            (xs[pin] - 7, 77), (xs[pin], 84), (xs[pin] + 7, 77))
        pg.draw.lines(face, DARK, False, arrow, 6)
        pg.draw.lines(face, TRACE[value], False, arrow, 3)
        face.blit(nano_signal(pin, value), (xs[pin] - 10, 26))
        if phase is not None and value is not None and all(supply):
            t = (phase - .56) / .44 if output else phase / .46
            if 0 <= t <= 1:
                moving_bit(face, path, value, t, inset=0 if output else 16, stop=16 if output else 0, size=4)


def inverter_rows(height, above):
    """Separate role legends from the live path even on a legacy 28px case."""
    slots, trace = height // 4, height // 3 - 1
    return (slots, height - 1 - trace) if above else (height - 1 - slots, trace)


@lru_cache(maxsize=128)
def inverter_case(width, above, xs, values, supply, height=42):
    """Print the four roles next to the real legs on either bank, including edge placements."""
    face = pg.Surface((width, height))
    enabled = all(supply)
    face.fill(DARK)
    rim = ENABLED if enabled else "#586981"
    pg.draw.rect(face, rim, (1, 1, width - 2, height - 2), 2, border_radius=3)
    face.fill("#0d463d" if enabled else "#18293e", (3, 3, width - 6, height - 6))
    # At the far right EN wraps to the leftmost hole. Keep the legends upright.
    shift = 10 if xs[-1] < 12 else -10 if xs[-1] > width - 12 else 0
    y, row = inverter_rows(height, above)
    for x, name, color in zip(xs, ("IN", "OUT", "P+", "EN"),
                              (SHINE, SHINE, "#ffae94", "#8cdeff"), strict=True):
        px = x + shift
        face.fill(color, (x - 2, 0 if above else height - 3, 5, 3))
        lettering(face, name, (px, y), color, 22 if name == "OUT" else 16)
    mid = width // 2
    plate = pg.Rect(mid - 17, row - 6, 35, 13)
    pg.draw.rect(face, rim, plate, 0 if enabled else 1, border_radius=3)
    if enabled:
        face.fill("#edfff1", (mid - 14, row - 6, 29, 1))
    lettering(face, "NOT", (mid, row), DARK if enabled else SHINE, 27)
    for x, bit, output in ((14, values[0], False), (width - 15, values[1], True)):
        signal_window(face, (x, row), bit, output, compact=height < 34)
        left = mid + 19 if output else 24
        right = width - 25 if output else mid - 19
        color = TRACE[bit] if enabled and bit is not None else "#526579"
        face.fill(color, (left, row - 1, right - left, 3))
        pg.draw.polygon(face, color, ((right - 5, row - 4), (right, row), (right - 5, row + 4)))
    return face


def inverter_frame(width, above, xs, values, supply, phase, *, height=42):
    """Follow one bit through NOT. Keep the same simple face while the player inspects it."""
    image = inverter_case(width, above, xs, values, supply, height)
    if phase is None or not 0 <= phase <= 1 or not all(supply) or None in values:
        return image
    image = image.copy()
    mid = width // 2
    _, row = inverter_rows(height, above)
    if .45 <= phase <= .55:
        pg.draw.rect(image, "#f5fff0", (mid - 17, row - 6, 35, 13), 1, border_radius=3)
    else:
        output = phase > .55
        start, end = (mid + 21, width - 27) if output else (26, mid - 21)
        progress = (phase - .55) / .45 if output else phase / .45
        moving_bit(image, ((start, row), (end, row)), values[int(output)], progress)
    return image


def memory_frame(size, above, xs, values, phase, saved=None):
    """Draw the label, storage cell and two signal paths at the case's real size."""
    width, height = size
    face = pg.Surface(size)
    face.fill(DARK)
    pg.draw.rect(face, "#637491", (1, 1, width - 2, height - 2), 1, border_radius=3)
    face.fill("#182940", (3, 2, width - 6, height - 4))
    middle = width // 2
    face.fill(CHIP_COLORS["DFF"], (middle - 15, 1, 31, 1))
    lettering(face, "DFF", (middle, 7), SHINE, 22)

    row = height // 2 + 5
    edge = 0 if above else height - 1
    for x, bit in zip(xs, values, strict=True):
        pg.draw.line(face, TRACE[bit], (x, edge), (x, row), 3)
    storage_cell(face, (middle, row), (xs[0], row), (xs[1], row), values, phase, mounted=True, saved=saved)
    for i, (x, bit) in enumerate(zip(xs, values, strict=True)):
        # Shift outward within each lead, making room for the clock and the stored bit.
        center = x + (4 if i else -4), min(row, height - 11)
        signal_window(face, center, bit, i == 1, width=19)
    return face


def gate_panel(size, above):
    """Reserve the space between the contact legends and the far rim."""
    width, height = size
    near = 14 if height < 34 else 20
    return pg.Rect(3, near if above else 3, width - 6, height - near - 3)


@lru_cache(maxsize=512)
def diagram(label, size, above, xs, values, supply, inspect):
    """Route the traces from the real pin columns. The bottom bank reads upright."""
    width, height = size
    face = pg.Surface(size)
    tint = CHIP_COLORS[label]
    face.fill(DARK)
    face.fill("#516781", (2, 2, width - 4, height - 4))
    face.fill("#10233b", (3, 4, width - 6, height - 8))
    near = 0 if above else height - 1
    badge_row = 7 if height < 34 else 10
    panel = gate_panel(size, True)
    row = panel.centery
    scale = 1 if height < 34 else 2

    def local(x, y):
        return x, y if above else height - 1 - y

    face.fill(tint, (5, height - 3 if above else 1, width - 10, 2))
    count = len(values)
    for j, wired in enumerate(supply):
        x = xs[count + j]
        color = ("#ff9787", "#66acff")[j] if wired else "#9c6c60"
        pg.draw.line(face, color, (x, near), local(x, badge_row - 5), 5)
        if not wired:
            face.fill("#ffb07d", (x - 1, local(x, badge_row - 6)[1], 3, 2))
    name_x = (xs[0] + xs[1]) // 2
    gate_x = (xs[1] + xs[2]) // 2
    shape = pg.transform.scale_by(symbol(label), scale)
    gate = shape.get_rect(center=local(gate_x, row))
    paths = tuple(
        (local(x, badge_row), local(x, lane), local(gate.left, lane))
        for x, lane in zip(xs[:2], (row + 2 * scale, row - 2 * scale), strict=True)
    )
    out = xs[2]
    paths += ((local(gate.right - 1, row), local(out, row), local(out, badge_row)),)
    for j, (path, value) in enumerate(zip(paths, values, strict=True)):
        color = TRACE[value]
        pg.draw.line(face, color, (xs[j], near), local(xs[j], badge_row), 3)
        if not inspect:
            trace = color if all(supply) and value is not None else "#4d5d77"
            pg.draw.lines(face, trace, False, path, 2)
        signal_window(face, local(xs[j], badge_row), value, j == count - 1, compact=height < 34)
    lettering(face, label, local(name_x, badge_row), SHINE, 31)
    if inspect:
        shape = symbol(label)
        face.blit(shape, shape.get_rect(center=local(gate_x, badge_row)))
    else:
        face.blit(shape, gate)
    return face, paths, gate


def gate_frame(module, rect, contacts, values, supply, phase, *, inspect=False, saved=None):
    """Follow the inputs into the symbol, then carry the resolved bit to its pin."""
    above = contacts[0][1] < rect.top
    xs = tuple(x - rect.x for x, _ in contacts)
    if module.enable:
        return inverter_frame(rect.w, above, xs, values, supply, phase, height=rect.h)
    if module.label == "D flip-flop":
        return memory_frame(rect.size, above, xs, values, phase, saved)
    image, paths, gate = diagram(chip_label(module), rect.size, above, xs, values, supply, inspect)
    if inspect:
        image = image.copy()
        # Open just the lower half of the case. Keep all live pin badges in place.
        panel = gate_panel(rect.size, above)
        network = pg.Surface(panel.size)
        network.fill("#10233b")
        switches(network, module, values, phase, all(supply), out=xs[len(values) - 1] - 3, above=above)
        image.blit(network, panel)
    elif all(supply) and phase is not None and 0 <= phase <= 1:
        image = image.copy()
        if .43 <= phase <= .58 and values[-1] is not None:
            pg.draw.rect(image, TRACE[values[-1]], gate.inflate(3, 2), 1, border_radius=3)
        for i, (path, bit) in enumerate(zip(paths, values, strict=True)):
            output = i == len(values) - 1
            t = (phase - .56) / .44 if output else phase / .46
            if bit is None or not 0 <= t <= 1:
                continue
            # Leave the full three-pixel spark radius outside the live reading.
            clearance = 10 if rect.h < 34 else 13
            moving_bit(image, path, bit, t, inset=0 if output else clearance, stop=clearance if output else 0)
    return image


def switches(screen, module, values, phase, enabled, *, out=None, above=True, console=None, inline=False):
    """Draw the same switch paths and pulses on the chip and in the magnified key."""
    tiny = out is not None
    height = screen.get_height()
    center_y = height // 2
    separation = 8 if inline else min(6, (height - 3) // 2)

    def line(on):
        return HIGH if on else "#50728d"

    def pt(x, y):
        if tiny:
            py = min(height - 2, max(1, center_y + round((y - 179) * separation / 22)))
            return 6 + round((x - 973) * (out - 6) / 256), py
        return x, y

    width, radius = (2, 1 if height < 16 else 2) if tiny else (3, 4)
    if inline:
        width = radius = 3
    rows = SWITCHES[module.op]
    pulses = []
    # Show how far supply can travel. The trainer requires every input
    # before a branch can reach the output, even for OR with a known 1.
    resolved = enabled and None not in values
    for j, row in enumerate(rows):
        y = 179 if len(rows) == 1 else 157 + 44 * j
        path = [(976, 179), (988, 179), (988, y)]
        active = enabled
        pg.draw.lines(screen, line(active), False, [pt(*p) for p in path], width)
        x = 988
        for k, (index, required) in enumerate(row):
            mid = 1101 if len(row) == 1 else 1049 + 104 * k
            a, b = (mid - 17, y), (mid + 17, y)
            missing = enabled and values[index] is None
            closed = values[index] == required
            pg.draw.line(screen, line(active), pt(x, y), pt(*a), width)
            if missing:
                # A gap is unknown. A raised blade is a known, open switch.
                end = a
                r = 2 if tiny and not inline else 5
                cx, cy = pt(mid, y)
                pg.draw.rect(screen, GAP, (cx - r, cy - r, 2 * r + 1, 2 * r + 1), 1 if r == 2 else 2)
            else:
                lift = 20 if inline else 14 if tiny else 10
                end = b if closed else (b[0] - 3, y - lift)
                pg.draw.line(screen, line(active), pt(*a), pt(*end), width)
            if active:
                path.append(a)
                if not missing:
                    path.append(end)
            pg.draw.circle(screen, line(active), pt(*a), radius)
            active = active and closed
            pg.draw.circle(screen, line(active), pt(*b), radius)
            if not tiny:
                pin = module.pins[index]
                if values[index] is None:
                    center(console, f"{pin} = ?", (mid, y - 23), 14, GAP)
                elif closed:
                    # A check confirms this contact, even when an earlier switch
                    # blocks the gold path. A low input can close a switch too.
                    label = f"{pin} = {required}"
                    center(console, label, (mid - 7 if enabled else mid, y - 23), 14, MINT if enabled else FOAM)
                    if enabled:
                        left = mid + font(14).size(label)[0] // 2 - 3
                        for col, level in enumerate((1, 2, 3, 2, 1, 0)):
                            screen.fill(MINT, (left + 2 * col, y - 27 + 2 * level, 2, 4))
                else:
                    center(console, f"{pin} needs {required}", (mid, y - 23), 14, WHITE)
            x = b[0]
        active = active and resolved
        tail = ((1214, y), (1214, 179), (1226, 179))
        pg.draw.lines(screen, line(active), False, [pt(x, y), *(pt(*p) for p in tail)], width)
        if active:
            path.extend(tail)
        if enabled and phase is not None:
            path = tuple(path)
            lengths = arc_lengths(path)
            travel = phase * 305
            if travel < lengths[-1]:
                pulses.append(pt(*along(path, lengths, travel)[1]))
    pg.draw.line(screen, line(values[-1]), pt(1214, 179), pt(1229, 179), width)
    if tiny:
        if not inline:
            pg.draw.line(screen, TRACE[values[-1]], (out, center_y), (out, 0 if above else height - 1), 2)
        pg.draw.rect(screen, HIGH if enabled else GAP, (2, center_y - 4, 9, 9))
        if enabled:
            screen.fill(DARK, (4, center_y, 5, 1))
            screen.fill(DARK, (6, center_y - 2, 1, 5))
        else:
            pg.draw.line(screen, DARK, (4, center_y - 2), (8, center_y + 2))
            pg.draw.line(screen, DARK, (4, center_y + 2), (8, center_y - 2))
    for head in pulses:
        pg.draw.circle(screen, DARK if tiny else HIGH, head, radius + 1)
        pg.draw.circle(screen, WHITE, head, min(radius, 3))


def input_keys(g, *, clock=False):
    """Keep the same visible key bindings on the switch and memory diagrams."""
    c = g.c
    buttons = gate_buttons(g)
    help_text = "Use the buttons below or press a key." if buttons else "The rising edge takes the sample."
    if c.wire_keys and buttons:
        help_text = "Numbers choose a wire color."
    elif buttons and (clue := getattr(g, "power_clue", None)):
        help_text = f"Check {clue.pin} before testing inputs."
    c.text(help_text, 956, 239, 15, WHITE)
    for j, pin in enumerate(buttons):
        x = 958 + 73 * j
        if not c.wire_keys:
            c.box((x, 262, 25, 23), DEEP, FOAM)
            center(c, j + 1, (x + 12, 273), 15, WHITE)
        value = None if pin in g.circuit.undriven_buttons else g.bits[pin]
        center(c, f"{pin} {'?' if value is None else value}", (x + (16 if c.wire_keys else 44), 273), 15, TRACE[value])
    if clock:
        x = 958 + 73 * len(buttons)
        c.box((x, 262, 25, 23), DEEP, HIGH)
        center(c, "T", (x + 12, 273), 15, HIGH)
        c.text("Tick" if buttons else "Press T or click Tick below", x + 33, 264, 15, WHITE)


def source_caption(circuit, pin):
    """A short can invalidate the reading even when the input has a wire."""
    if circuit.short:
        return "Conflict"
    if button := circuit.idle_button(pin):
        return f"{button[0]} no power"
    source = circuit.signal_source(circuit.nodes[pin])
    return f"From {source}" if source else "No source"


def memory_view(g, module):
    """Compare the last capture with the live D input, including simultaneous feedback."""
    c = g.c
    d, q = module.pins
    values, _ = gate_values(g, module)
    tint = CHIP_COLORS["DFF"]
    c.box(PANEL, SEA, tint)
    c.text("D flip-flop", 956, 30, 15, tint, True)
    c.text("Memory", 1177, 30, 15, FOAM)
    c.text(f"Tick captures {d} and updates {q}.", 956, 54, 16, WHITE)
    phase = gate_phase(g, module)
    storage_cell(c.screen, (1101, 106), (1040, 106), (1161, 106), values, phase,
                 large=True, inspector=True, saved=g.bits[q])
    pending = g.next_memory
    wave, when = (paused_wave, g.blocked_tick_at) if pending is None else (clock_wave, g.tick_pulse_at)
    wave(c.screen, (1064, 135, 74, 12), None if c.reduced_motion or when is None else g.time - when)
    if pending is None:
        status, status_ink = "Clock paused", CASE_TRACE
    elif g.tick_at is not None:
        status, status_ink = f"Sampled {d} = {g.bits[q]}", MINT
    else:
        status, status_ink = "Rising edge", MINT
    center(c, status, (1101, 158), 15, status_ink)
    readouts = ((952, "Incoming", d, values[0], source_caption(g.circuit, d)),
                (1159, "Saved", q, g.bits[q], "Until Tick"))
    for x, title, pin, value, detail in readouts:
        c.box((x, 77, 91, 75), DEEP, TRACE[value])
        center(c, title, (x + 45, 89), 16, FOAM)
        center(c, f"{pin} = {'?' if value is None else value}", (x + 45, 114), 21, TRACE[value])
        center(c, detail, (x + 45, 139), 13, FOAM)

    if pending is None:
        if g.circuit.short:
            note = "Short circuit. The pins have no valid reading. Q keeps its bit. Choose Check circuit."
        elif button := g.circuit.idle_button(d):
            note = f"{d} is wired to {button[0]}. " + g.power_note(button[1], "+") + " The stored bits stay put."
        else:
            note = f"No signal at {g.missing_data}. Connect every D input before Tick. The stored bits stay put."
        wrap(c, note, (956, 176, 291, 103), 16, WHITE, 4)
        return
    width = len(pending)
    now = f"{g.memory_value(g.bits):0{width}b}"
    after = f"{g.memory_value(pending):0{width}b}"
    if g.tick_at is None:
        heading, capture = "Stored now", now
    else:
        before = f"{g.tick_from:0{width}b}"
        heading = "Last Tick"
        capture = f"held {now}" if before == now else f"{before} to {now}"
    future = f"holds {now}" if now == after else f"{now} to {after}"
    for y, title, value, ink in ((172, heading, capture, FOAM), (194, "Next Tick", future, MINT)):
        c.text(title, 956, y, 16, ink)
        c.text(value, 1100, y, 16, ink)
    note = "Both sample together. Read Q1 Q0." if width == 2 else f"{q} holds its value between ticks."
    c.text(note, 956, 218, 15, WHITE)
    input_keys(g, clock=True)


def inverter_status(g, module, supply):
    """Name the powered case independently of the input and output bits."""
    if not supply[0]:
        return "Conflict" if g.circuit.short else "No power"
    if module.enable not in g.live.levels:
        return "Waiting"
    return "Enabled" if supply[1] else "Disabled"


def button_change_warning(g, button):
    """Describe the risk before asking the player to change an input."""
    if lamp := g.circuit.bare_after_toggle(tuple(g.bits.items()), button):
        return f"Check LED {lamp} for a series resistor before changing {button}."


def inverter_view(g, module, focus=None):
    """Show only the four live terminals. The green lamp tracks EN separately from OUT."""
    c = g.c
    clue = getattr(g, "enable_clue", None)
    checked = clue and clue.gate == module
    values, supply = gate_values(g, module)
    enabled = all(supply)
    source = g.circuit.signal_source(g.circuit.nodes[module.enable])
    idle_enable = g.circuit.idle_button(module.enable)
    control = source if source not in ("+", "-") else None
    buttons = gate_buttons(g) if not g.circuit.short else ()
    color = ENABLED if enabled else FOAM
    risk = None
    enable_risk = None
    # An undriven pad can still share a strip with another part's output.
    linked = g.circuit.wrong_feed(module.enable, "-") if not (source or idle_enable) else None
    if not supply[0] and not g.circuit.short and not g.circuit.wrong_feed(module.power, "+"):
        risk = gate_feed_warning(g.circuit, g.evaluate_wiring, ((module.power, "+"),))
    elif supply[0] and not (source or idle_enable or linked):
        enable_risk = gate_feed_warning(g.circuit, g.evaluate_wiring, ((module.enable, "-"),), action="enabling NOT")
    elif supply[0] and control in buttons:
        enable_risk = button_change_warning(g, control)
    c.box(PANEL, SEA, color)
    c.text("NOT", 956, 31, 17, color, True)
    c.box((1126, 27, 120, 25), color if enabled else DEEP, color)
    status = inverter_status(g, module, supply)
    center(c, status, (1186, 39), 16, DARK if enabled else WHITE)
    for x, role, pin, value in zip((955, 1153), ("Input", "Output"), module.pins, values, strict=True):
        c.box((x, 64, 94, 61), DEEP, TRACE[value])
        if pin == focus:
            pg.draw.rect(c.screen, HIGH, (x - 2, 62, 98, 65), 3)
        center(c, f"{role}  {pin}", (x + 47, 79), 15, FOAM)
        center(c, "?" if value is None else value, (x + 47, 106), 21, TRACE[value], True)
    center(c, "flips to" if enabled else "off", (1101, 94), 16, color)
    for i, (role, pin) in enumerate((("Power", module.power), ("Enable", module.enable))):
        y = 137 + 28 * i
        if pin == focus:
            pg.draw.rect(c.screen, HIGH, (951, y - 4, 302, 27), 2)
        c.text(role, 957, y, 16, WHITE)
        c.text(pin, 1034, y, 16, WHITE)
        if g.circuit.short:
            state = "Check wiring"
        elif i and idle_enable:
            state = f"{idle_enable[0]} no power"
        elif i and control:
            state = f"{control} = {g.live.levels.get(pin, '?')}"
        elif i and source == "+":
            state = "High (1)"
        elif i and linked:
            state = f"{linked} = ?"
        elif i and enable_risk and not source:
            state = "Check wiring"
        elif not i and g.circuit.wrong_feed(pin, "+"):
            state = "Wrong feed"
        elif not i and risk:
            state = "Check wiring"
        elif not i and not supply[i]:
            state = rail_caption(pin, "+")
        elif not supply[i]:
            state = "No signal"
        else:
            state = "Connected" if not i else "Low (0)"
        c.text(state, 1117, y, 16, ENABLED if supply[i] else HIGH)
    if g.circuit.short:
        note = f"Choose {getattr(g, 'check_caption', 'Run circuit')} to find the conflict."
    elif g.circuit.bare_leds:
        note = f"Protect LED {min(g.circuit.bare_leds)} with a resistor first."
    elif not supply[0]:
        note = risk or g.power_note(module.power, "+")
    elif idle_enable:
        note = g.power_note(idle_enable[1], "+")
    elif enable_risk:
        note = enable_risk
    elif linked:
        note = f"EN connects to {linked}. Trace that connection before adding a wire."
    elif checked:
        note = clue.advice if source == "+" else clue.summary
    elif control and module.enable not in g.live.levels:
        pin = g.circuit.floating_input
        note = f"{control} has no signal. " + (f"Check {pin} first." if pin else "Check the wiring before EN.")
    elif control and control not in buttons and not enabled:
        note = f"{control} sends 1 to EN. NOT lights when {control} sends 0."
    elif control and not enabled:
        note = f"Set {control} to 0 to enable NOT."
    elif not enabled and getattr(g, "power_clue", None):
        note = f"Check {module.enable}. Is EN low?"
    elif source == "+":
        note = f"Red + holds EN high. Separate {module.enable} from red + first."
    elif not enabled:
        note = "A low signal (0 V) enables NOT. What can send EN a 0?"
    elif button := g.circuit.idle_button(module.pins[0]):
        note = f"{button[0]} needs power. " + g.power_note(button[1], "+")
    elif values[0] is None:
        note = f"Send a signal to {module.pins[0]} to see the flip."
    elif control and control not in buttons:
        note = f"{control} sends 0 to EN. Green stays on even when OUT is 0."
    elif control:
        note = f"Set {control} to 1 to disable NOT."
    elif buttons:
        note = "Green stays on even when OUT is 0."
    else:
        note = "A green gate flips 0 to 1 and 1 to 0."
    wrap(c, note, (956, 198, 291, 40), 15, WHITE, 2)
    if buttons:
        input_keys(g)


def switch_view(g, module, focus=None):
    """Explain a hovered chip through an equivalent switch circuit using its actual bits."""
    c = g.c
    values, supply = gate_values(g, module)
    label = module.op
    c.box(PANEL, SEA, CHIP_COLORS[label])
    c.text(label, 956, 30, 17, CHIP_COLORS[label], True)
    c.text("Switch model", 1136, 30, 15, FOAM)
    missing_rails = open_gate_rails(module, supply)
    wrong = [pin.replace("-", "−") for pin, rail in missing_rails
             if not g.circuit.short and g.circuit.wrong_feed(pin, rail)]
    risk = None
    if missing_rails and not (g.circuit.short or wrong):
        risk = gate_feed_warning(g.circuit, g.evaluate_wiring, missing_rails)
    if g.circuit.short:
        caption = "Short circuit"
    elif wrong:
        caption = "Wrong feed at " + " and ".join(wrong)
    elif risk:
        caption = "Check wiring before adding power"
    elif missing_rails:
        caption = " · ".join(rail_caption(pin, rail) for pin, rail in missing_rails)
    elif focus in (module.power, module.ground):
        voltage = "5 V" if focus == module.power else "0 V"
        caption = f"{focus.replace('-', '−')} connected to {voltage}"
    else:
        caption = None
    if caption:
        show(c, (956, 49, 290, 25), caption, HIGH, 23)
    else:
        c.text(RULES[label], 956, 54, 16, WHITE)
    enabled = all(supply) and not g.circuit.short
    status = "Output" if values[-1] is not None else "Waiting"
    if not enabled:
        status = "Conflict" if g.circuit.short else "No power"
    for j, (pin, value) in enumerate(zip(module.pins, values, strict=True)):
        output = j == len(values) - 1
        x = 1154 if output else 955 + 98 * j
        edge = TRACE[value] if output else EDGE
        c.box((x, 76, 93, 41), DEEP, GAP if value is None and (not output or not enabled) else edge)
        if pin == focus:
            pg.draw.rect(c.screen, HIGH, (x - 1, 75, 95, 43), 2)
        title = status if output else source_caption(g.circuit, pin)
        center(c, title, (x + 46, 86), 14, FOAM)
        digits = "?" if value is None else str(int(value))
        center(c, f"{pin} = {digits}", (x + 46, 105), 16, TRACE[value])
    c.box((955, 120, 292, 96), DEEP, EDGE)
    switches(c.screen, module, values, gate_phase(g, module), enabled, console=c)
    pg.draw.circle(c.screen, HIGH if enabled else GAP, (973, 179), 11)
    center(c, "1" if enabled else "×", (973, 179), 15, DEEP)
    pg.draw.circle(c.screen, TRACE[values[-1]], (1229, 179), 11)
    center(c, "?" if values[-1] is None else str(values[-1]), (1229, 179), 15, DEEP)
    if g.circuit.short:
        note = "Separate the conflicting connections before reading this gate."
    elif enabled and None not in values:
        if gate_buttons(g):
            note = ("Gold path complete. Output is 1." if values[-1]
                    else "Complete either path to make 1." if len(SWITCHES[label]) > 1
                    else "Close both switches to make 1.")
            c.text(note, 956, 220, 15, WHITE)
            input_keys(g)
            return
        note = "A switch closes when its input matches its label. A complete gold path makes 1."
    elif not enabled:
        note = risk or " ".join(g.power_note(pin, rail) for pin, rail in missing_rails)
    else:
        missing = [pin for pin, value in zip(module.pins[:-1], values[:-1]) if value is None]
        idle = dict(pair for pin in missing if (pair := g.circuit.idle_button(pin)))
        if idle:
            steps = (g.power_note(pin, "+") for pin in dict.fromkeys(idle.values()))
            note = "Button power is missing. " + " ".join(steps)
        else:
            note = "No signal at " + " or ".join(missing) + ". Both inputs need a 0 or 1 before the gate can send a result."
    wrap(c, note, (956, 225, 291, 58), 15, WHITE, 2)
