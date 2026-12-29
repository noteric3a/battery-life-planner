"""A small live view of the objective, separate from circuit validation."""

from dataclasses import dataclass
from functools import cache
from math import sin

import pygame as pg

from battery_quest.common.console import GOLD, MINT, RED, WHITE
from battery_quest.island import (
    feeder_station, hydrophone_station, inspection_belt, message_receiver, optical_bench, radio_scanner,
    sensor_sampler, tag_reader,
)
from battery_quest.island.aurora import flight_icon
from battery_quest.island.aurora_levels import ORBIT, PAIR_GOALS, SINGLE_GOALS
from battery_quest.island.extractor_station import draw_extractor, request_badge
from battery_quest.island.fixtures import fixture_name, harbor_icon, voter, watch_icon
from battery_quest.island.gate_display import TRACE, gate_values
from battery_quest.island.island_art import DEEP, FOAM, center
from battery_quest.island.island_meter import divider_drops, tip_to_ground
from battery_quest.island.island_nano import NANO_NAMES, power_status
from battery_quest.island.island_parts import icon_state, ordered_lamps, pixel_part, scene_lamps
from battery_quest.island.island_route import COVE, DUAL_LAMPS, INVERTER_PAIRS, PAIR_MEMORY, SINGLE_MEMORY, region
from battery_quest.island.pier_instruments import station, station_values
from battery_quest.island.pump_station import draw_pump


@cache
def horizon(world, stop):
    """Draw a miniature waterfront with a different skyline for each stop."""
    sky, shore, reflection = {
        0: ("#3b507e", "#112945", "#4787ad"),
        1: ("#215b55", "#102f38", "#439b85"),
        2: ("#632f5e", "#231c42", "#ac5e72"),
        4: ("#383572", "#181941", "#30aaac"),
    }[world]
    s = pg.Surface((146, 28))
    s.fill(sky)
    s.fill(shore, (0, 18, 146, 10))
    for j in range(20):
        x = (59 * j + 13 * stop) % 146
        y = (7 * j + stop) % 14
        s.set_at((x, y), "#a9daff")
        size = (x + stop) % 7 + 2
        s.fill(shore, (x, 18 - size, 6, size))
        if world == 1:
            pg.draw.circle(s, shore, (x + 3, 18 - size), 5)
        if world == 4:
            pg.draw.polygon(s, reflection, [(x, 18), (x + 3, 18 - size), (x + 8, 18)])
        if world == 2:
            s.fill("#ffaf62", (x + 1, 19 - size, 1, 2))
        s.fill(reflection, (x, 20 + y % 8, size, 1))
    return pg.transform.scale_by(s, 2)


def monitor_area(g, bottom):
    """Never let a hidden readout react through a card, tutorial or oscilloscope."""
    compact = g.level.open_gates or g.level.programmable
    if not g.dock and "W" not in g.level.pins and bottom <= (293 if compact else 302):
        if area := pair_window(g):
            return area
        sensor_hold = g.number == sensor_sampler.STOP and g.circuit.memory_bypass
        if ((g.number in SINGLE_GOALS or g.number in SINGLE_MEMORY) and bottom <= (230 if compact else 237)
                and g.mode == "play"
                and g.inspected_gate is None and not g.circuit.bare_leds and (sensor_hold or not g.circuit.error)):
            return TICK_WINDOW.move(0, -7 if compact else 0)
        return LAMP_WINDOW.move(0, -7 if compact else 0)


LAMP_WINDOW = pg.Rect(955, 304, 292, 56)
TICK_WINDOW = pg.Rect(955, 241, 292, 119)
SHORT_PAIR = pg.Rect(955, 267, 292, 86)
CARRY = pg.Rect(1103, 220, 146, 42)
FLIGHT = pg.Rect(955, 418, 292, 42)
PAIRED = (*PAIR_MEMORY, *PAIR_GOALS)


def pair_window(g, *, behind_inspector=False):
    """Use the shorter pair of pictures below four library rows, clear of Add gate."""
    if (getattr(g, "number", None) in PAIRED and g.mode == "play" and not g.installing
            and (behind_inspector or g.inspected_gate is None) and not g.circuit.error and not g.circuit.bare_leds):
        return SHORT_PAIR if g.number in (45, 20) or g.level.open_gates else TICK_WINDOW


def tick_panel(area, j):
    return pg.Rect(area.x + j * 157, area.y, 135, area.h)


def pair_lamp_at(g, pos):
    """L1 and L0 each occur twice. Both pictures of a lamp point to that same physical part."""
    if (area := pair_window(g)) and area.collidepoint(pos):
        for j in (0, 1):
            panel = tick_panel(area, j)
            if panel.collidepoint(pos):
                lamp = scene_lamps(g.level, g.number)[int(pos[0] >= panel.centerx)]
                return g.level.modules.index(lamp)


def carry_gate(g):
    """The seventh card leaves one space for the AND gate's real input and output readings."""
    if (getattr(g, "number", None) == 45 and g.mode == "play" and not g.installing
            and g.inspected_gate is None and not g.circuit.short):
        return next(i for i, m in enumerate(g.level.modules) if m.op == "AND")


def draw_carry(g, i):
    module = g.level.modules[i]
    (a, b, bit), _ = gate_values(g, module)
    active = g.can_frame and CARRY.collidepoint(g.pointer)
    x, y = CARRY.center
    g.c.box(CARRY, DEEP, GOLD if active else TRACE[bit])
    # Only claim that P is the carry when it agrees for every stored pair, even with custom wiring.
    carry = not g.circuit.error and all(row.levels["P"] == (row.levels["A"] & row.levels["Q0"])
                                        for row in g.circuit.rows)
    name = "Carry" if carry else "AND"
    center(g.c, f"{name}   P = {bit if bit is not None else '?'}", (x, y - 10), 15, TRACE[bit])
    inputs = "    ".join(f"{p}={v if v is not None else '?'}" for p, v in zip(module.pins, (a, b)))
    center(g.c, inputs, (x, y + 9), 14, WHITE)


def lamp_after_tick(g, lamp):
    """Hold the real switches steady and evaluate L after one simultaneous clock edge."""
    pending = g.next_memory
    future = g.row_for({**g.bits, **pending})
    return pending["Q0"], lamp.pins[0] in future.lit


def compare_tick(g, lamp, focused, area):
    """Match the two pictures in the practice lesson, using this circuit's actual readings."""
    c = g.c
    value, lit = lamp_after_tick(g, lamp)
    sky = horizon(region(g.number), g.number)
    frames = (("NOW", g.bits["Q0"], icon_state(g, lamp)), ("AFTER TICK", value, (lit,)))
    reader = g.number == tag_reader.STOP
    projected = g.row_for({**g.bits, "Q0": value}) if reader else None
    for j, (label, bit, art) in enumerate(frames):
        panel = tick_panel(area, j)
        x = panel.left
        cx = panel.centerx
        color = MINT if j == 0 else FOAM
        c.box(panel, DEEP, GOLD if focused else color)
        center(c, label, (cx, panel.y + 15), 14, color, True)
        c.screen.blit(sky, (x + 3, panel.y + 30), (3 + 157 * j, 0, 129, 56))
        sprite = pixel_part(lamp, art, 3)
        c.screen.blit(sprite, sprite.get_rect(center=(cx, panel.y + (63 if reader else 58))))
        if reader:
            pulse = tag_reader.command(g.circuit, projected if j else g.live)
            center(c, f"Q0 {bit}", (cx, panel.y + 32), 15, WHITE)
            center(c, tag_reader.STATES[pulse], (cx, panel.bottom - 13), 16, GOLD if pulse == "1" else FOAM)
        else:
            center(c, f"Q0 {bit}", (cx - 31, panel.bottom - 16), 15, WHITE)
            center(c, "L ON" if art[0] else "L OFF", (cx + 29, panel.bottom - 16), 15, GOLD if art[0] else FOAM)
    x, y = area.center
    pg.draw.polygon(c.screen, GOLD, ((x - 6, y - 9), (x + 7, y), (x - 6, y + 9)))


def compare_pair(g, lamps, focus, area):
    """Evaluate both lamps from a single future row. Only the current pair can animate."""
    c = g.c
    sky = horizon(region(g.number), g.number)
    future = g.row_for({**g.bits, **g.next_memory})
    height = 40 if area == SHORT_PAIR else 56
    for j, label in enumerate(("NOW", "AFTER TICK")):
        panel = tick_panel(area, j)
        color = MINT if not j else FOAM
        c.box(panel, DEEP, color)
        center(c, label, (panel.centerx, panel.y + 12), 14, color, True)
        y = panel.centery - height // 2
        c.screen.blit(sky, (panel.x + 3, y), (3 + 157 * j, 0, 129, height))
        for i, lamp in enumerate(lamps):
            cell = lamp_cell(panel, 2, i)
            pin = lamp.pins[0]
            art = (pin in future.lit,) if j else icon_state(g, lamp)
            name = f"{lamp.fixture[0].upper()} {pin}" if g.number == 20 else pin
            reading = f"{name}={int(art[0])}"
            if g.number == inspection_belt.STOP:
                value = inspection_belt.output(g.circuit, future if j else g.live, pin)
                if j:
                    art = inspection_belt.art_state(value)
                center(c, pin, (cell.centerx, panel.y + 29), 14, WHITE)
                reading = inspection_belt.label(pin, value)
            sprite = pixel_part(lamp, art, 2)
            c.screen.blit(sprite, sprite.get_rect(center=cell.center))
            center(c, reading, (cell.centerx, panel.bottom - 12), 15, GOLD if art[0] else FOAM)
            if lamp is focus:
                pg.draw.rect(c.screen, GOLD, cell.clip((cell.x, y, cell.width, height)), 2)
    x, y = area.center
    pg.draw.polygon(c.screen, GOLD, ((x - 6, y - 9), (x + 7, y), (x - 6, y + 9)))


def lamp_cell(area, count, j):
    width = area.width // count
    return pg.Rect(area.x + j * width, area.y, width, area.height)


def pump_cell(area):
    """Only the motor end of the panel points to the mounted driver LED."""
    return area.clip((area.x + 172, area.y, 120, area.height))


def input_strip(c, n, bits, x, y):
    """Show the fan's requests or the radio's incoming bits separately from L."""
    states = [bits.get(pin) for pin in "ABC"]
    if n == 9:
        for i, (pin, bit) in enumerate(zip("ABC", states, strict=True)):
            request_badge(c, pin, bit, (x + 12 + i * 46, y))
        count = sum(bit or 0 for bit in states)
        note = "Check PWR" if None in states else f"{count} bench{'es' if count != 1 else ''} asking"
        center(c, note, (x + 200, y), 16, GOLD if count or None in states else FOAM)
        return
    message_receiver.packet(c, bits, x + 3, y - 25)
    if None in states:
        center(c, "Check PWR", (x + 235, y), 15, GOLD)
        return
    count = sum(states)
    count_label = f"{count} one{'s' if count != 1 else ''}"
    center(c, f"{count_label}  ·  {'Odd' if count % 2 else 'Even'}", (x + 235, y), 16, GOLD if count % 2 else FOAM)


def draw_conditions(c, n, bits, x, y):
    """Keep the meaning of A and B alongside the parts, even when the lamp is dark."""
    for j, pin in enumerate("AB"):
        left = x + 73 * j
        center(c, pin, (left + 13, y + 13), 14, WHITE)
        if (value := bits.get(pin)) is None:
            center(c, "?", (left + 43, y + 13), 16, TRACE[None], True)
            label = "No PWR"
        else:
            image, label = harbor_icon(n, pin, value)
            c.screen.blit(image, (left + 25, y + 1))
        center(c, label, (left + 36, y + 36), 14, TRACE[value])


def watch_strip(g, y):
    """The two reports and C are inputs. Keep them separate from the actual output lamp."""
    c = g.c
    if g.circuit.short:
        return
    levels = g.live.levels if g.live else {}
    shared = "ABC" if g.number == 12 else "AB"
    live = {pin: levels.get(pin) for pin in "ABC" if pin not in g.circuit.undriven_buttons}
    if not any(live.get(p) is not None for p in shared):
        if shared == "ABC":
            center(c, "PWR supplies A, B and C. Connect red +.", (1101, y), 14, GOLD)
            return
        center(c, "A and B need PWR", (1050, y), 14, GOLD)
    for j, pin in enumerate("ABC"):
        x = 955 + j * 98
        bit = live.get(pin)
        if bit is None:
            if pin == "C" and g.number == 34:
                center(c, "C needs C+", (x + 47, y), 14, GOLD)
        else:
            art, label = watch_icon(g.number, pin, bit)
            c.screen.blit(art, art.get_rect(center=(x + 17, y)))
            center(c, f"{pin} {label}", (x + 63, y), 14, TRACE[bit])


def launch_cells(g):
    """The three fixed chips fit above the feeder monitor."""
    if (getattr(g, "number", None) != 12 or g.mode != "play" or g.installing
            or g.inspected_gate is not None or g.circuit.short):
        return ()
    gates = (i for i, m in enumerate(g.level.modules) if m.op)
    return tuple((i, pg.Rect(955 + 98 * j, 272, 94, 26)) for j, i in enumerate(gates))


def grove_cells(g):
    """Give every mounted gate its own output, even when two share one card."""
    if (getattr(g, "number", None) not in (14, 37) or g.mode != "play" or g.installing
            or g.extra_gates or g.circuit.short or g.inspected_gate is not None):
        return ()
    gates = (i for i, m in enumerate(g.level.modules) if m.op and g.slots[i] is not None)
    return tuple((i, pg.Rect(955 + j * 74, 240, 70, 51)) for j, i in enumerate(gates))


def nano_cells(g):
    """One target per real Nano socket, plus the installed gate on the two relay puzzles."""
    if (getattr(g, "number", None) not in COVE or g.mode != "play" or g.installing
            or g.extra_gates or g.circuit.short or g.inspected_gate is not None):
        return ()
    parts = [(i, m) for i, m in enumerate(g.level.modules) if m.op and g.slots[i] is not None]
    nano = next(((i, m) for i, m in parts if m.is_controller), None)
    if not nano:
        return ()
    index, module = nano
    # For five parts, share the last empty card between 5V and GND.
    compact = len(g.level.modules) == 5
    x, y, step = (1103, 176 if g.level.open_gates else 189, 74) if compact else (955, 190, 148)
    power = tuple((index, pin, pg.Rect(x + j * step, y, step - 4, 42)) for j, pin in enumerate(("V", "G")))
    signals = [(index, p) for p in module.pins if p not in ("V", "G")]
    signals.extend((i, m.pins[-1]) for i, m in parts if not m.is_controller)
    step = 296 // len(signals)
    return power + tuple((i, p, pg.Rect(955 + j * step, 240, step - 4, 51))
                         for j, (i, p) in enumerate(signals))


def nano_reading(g, module, pin, *, detail=False):
    """The footer lists connected pins separately, so use its space to explain the value."""
    circuit = g.circuit
    if circuit.short:
        return "Conflict", RED
    if pin in ("V", "G"):
        state = power_status(circuit, pin)
        color = MINT if state in ("5 V", "0 V") else RED if state == "Wrong" else GOLD
        return ("Wrong source" if detail and state == "Wrong" else state), color
    values, supply = gate_values(g, module)
    if pin == module.pins[-1]:
        if not all(supply):
            if module.is_controller:
                pin, rail = circuit.controller_fault
                if detail:
                    return f"? Check {pin}", GOLD
                if circuit.wrong_feed(pin, rail):
                    return f"Check {pin}", RED
                return f"Need {pin}", GOLD
            return "Need +" if not supply[0] else "Need −", GOLD
        source = "Out" if module.is_controller else pin
    else:
        if button := circuit.idle_button(pin):
            return (f"? {button[0]} has no power" if detail else f"{button[0]} = ?"), GOLD
        source = circuit.signal_source(circuit.nodes[pin])
        if not source:
            return ("? Open" if detail else "Open"), FOAM
    bit = values[module.pins.index(pin)]
    if detail:
        return {0: "0 Low", 1: "1 High", None: "? Unknown"}[bit], TRACE[bit]
    return f"{source} = {bit if bit is not None else '?'}", TRACE[bit]


def draw_nano(g, contact):
    """Pair the labels printed on the board with the names in the circuit instructions."""
    focus = relay_at(g, g.pointer)
    for i, pin, rect in nano_cells(g):
        module = g.level.modules[i]
        label = f"{NANO_NAMES[pin]} ({pin})" if module.is_controller else module.op
        ink = {"V": "#ffaca1", "G": "#8bcaff"}.get(pin, WHITE if module.is_controller else MINT)
        marked = g.alert and g.indication and g.marked_hole == g.pins[pin]
        selected = focus == (i, pin) or g.pins[pin] == contact
        edge = GOLD if selected else RED if marked else ink if pin in ("V", "G") else FOAM
        g.c.box(rect, DEEP, edge)
        if selected or marked:
            pg.draw.rect(g.c.screen, edge, rect, 2)
        text, tint = nano_reading(g, module, pin)
        center(g.c, label, (rect.centerx, rect.centery - 10), 14, ink)
        center(g.c, text, (rect.centerx, rect.centery + 10), 15, tint)


def draw_votes(g):
    """Show the actual three voters independently of the player's gate outputs."""
    levels = g.live.levels if g.live else {}
    if g.circuit.unpowered_buttons:
        center(g.c, "Power PWR to count votes.", (1101, 228), 15, GOLD)
        return
    states = [levels.get(p) for p in "ABC"]
    if None in states:
        return
    for j, (pin, bit) in enumerate(zip("ABC", states, strict=True)):
        left = 1103 + j * 49
        center(g.c, pin, (left + 7, 198), 14, TRACE[bit])
        g.c.screen.blit(pg.transform.scale_by(voter(pin, bit), 2), (left + 13, 181))
    center(g.c, f"{sum(states)} yes    ·    Need at least 2", (1101, 228), 14, WHITE)


def draw_outputs(g, cells):
    """Keep output names, live values and hover targets aligned for each gate."""
    focus = relay_at(g, g.pointer)
    for i, rect in cells:
        m = g.level.modules[i]
        values, supply = gate_values(g, m)
        bit = values[-1]
        ink = MINT if all(supply) else FOAM
        focused = focus and focus[0] == i
        marked = g.alert and g.indication and g.marked_hole in (g.pins[p] for p in m.terminals)
        g.c.box(rect, "#103b36" if all(supply) else DEEP, GOLD if focused else RED if marked else ink)
        x, y = rect.left, rect.centery
        if g.number != 12:
            center(g.c, m.op, (rect.centerx, y - 10), 14, ink)
            center(g.c, f"{m.pins[-1]} = {bit if bit is not None else '?'}", (rect.centerx, y + 10), 15, TRACE[bit])
            continue
        center(g.c, m.op, (x + 24, y), 14, ink)
        center(g.c, m.pins[-1], (x + 54, y), 15, WHITE)
        center(g.c, "?" if bit is None else bit, (x + 78, y), 15, TRACE[bit], True)


@dataclass(frozen=True)
class LampPath:
    """The upper reading locates the actual source. The picture locates the lamp."""

    lamp: int
    source: tuple[int, str] | None
    reading: pg.Rect
    picture: pg.Rect

    def describe(self, g):
        """Read the highlighted path from actual input pins to its destination."""
        a, k = g.level.modules[self.lamp].pins
        if k in g.circuit.shared_return:
            return f"{k} shares a resistor. Give each lamp its own path to the blue − rail."
        if not self.source:
            return f"Trace both legs of this lamp. Check the signal at {a}, the return at {k} and the resistor."
        i, pin = self.source
        part = g.level.modules[i]
        levels = g.live.levels if g.live else {}
        if part.enable:
            _, supply = gate_values(g, part)
            state = "No power" if not supply[0] else "Enabled" if supply[1] else "Disabled"
            lead = f"{state} NOT   •   {part.pins[0]} = {levels.get(part.pins[0], '?')}"
        elif part.op:
            inputs = ", ".join(f"{p} = {levels.get(p, '?')}" for p in part.pins[:-1])
            lead = f"{part.op}   •   {inputs}"
        else:
            lead = "Button"
        result = f"sends {levels[pin]} to" if pin in levels else "has no signal for"
        return f"{lead}   •   {pin} {result} {a}."


def lamp_driver(circuit, lamp):
    """Name the physical feed through either resistor order, even before power arrives."""
    node = circuit.led_source(lamp.pins)
    pin = circuit.sources.get(node)
    if pin is None:
        unpowered = [p for p in circuit.undriven if circuit.nodes[p] == node]
        if len(unpowered) == 1:
            pin = unpowered[0]
    return pin


def lamp_paths(g):
    """Keep L1 on the left even when the lamp leads or the two AND gates change places."""
    if (getattr(g, "number", None) not in DUAL_LAMPS or g.mode != "play" or g.installing or g.dock
            or g.inspected_gate is not None or g.circuit.short):
        return ()
    paths = []
    for j, lamp in enumerate(ordered_lamps(g.level)):
        picture = lamp_cell(LAMP_WINDOW, 2, j)
        reading = pg.Rect(picture.left + 2, picture.top - 64, picture.w - 4, 55)
        pin = lamp_driver(g.circuit, lamp)
        source = next(((i, pin) for i, m in enumerate(g.level.modules) if pin in m.pins), None)
        paths.append(LampPath(g.level.modules.index(lamp), source, reading, picture))
    return tuple(paths)


def lamp_path_at(g, pos):
    """Only an uncovered, visible path can intercept the pointer."""
    if getattr(g, "number", None) in DUAL_LAMPS and 240 <= pos[1] < LAMP_WINDOW.bottom and g.can_frame:
        return next((p for p in lamp_paths(g) if p.reading.collidepoint(pos) or p.picture.collidepoint(pos)), None)


def draw_lamp_paths(g):
    paths = lamp_paths(g)
    if not paths:
        return
    roles = {35: ("Green L1", "Red L0"), 13: ("Twos L1", "Ones L0"), 36: ("Dock L1", "Dock L0")}
    c = g.c
    for path, role in zip(paths, roles[g.number], strict=True):
        cell = path.reading
        x, y = cell.center
        focused = g.can_frame and cell.collidepoint(g.pointer)
        lamp = g.level.modules[path.lamp]
        ink = FOAM
        name = "Check resistor" if lamp.pins[0] in g.circuit.bare_leds else "Check path"
        if lamp.pins[1] in g.circuit.shared_return:
            name, ink = f"{lamp.pins[1]} shared", GOLD
        elif path.source:
            i, pin = path.source
            part = g.level.modules[i]
            bit = g.live.levels.get(pin) if g.live else None
            name = f"{part.op or 'Button'}  {pin} = {bit if bit is not None else '?'}"
            ink = TRACE[bit]
        c.box(cell, DEEP, GOLD if focused else ink)
        center(c, name, (x, y - 10), 15, ink)
        center(c, role, (x, y + 11), 15, WHITE)
        if path.source:
            pg.draw.polygon(c.screen, ink, ((x - 6, cell.bottom), (x + 6, cell.bottom), (x, cell.bottom + 6)))


def relay_cells(g):
    """Follow two stages in their actual wiring order on a standard board."""
    if (getattr(g, "number", None) not in (9, 10, 27, 28, 29, 30, 31, *INVERTER_PAIRS) or g.mode != "play" or g.installing
            or g.inspected_gate is not None or g.circuit.short or g.extra_gates
            or not getattr(g, "show_relay_readings", True)):
        return ()
    i, j = (k for k, m in enumerate(g.level.modules) if m.op)
    if g.slots[i] is None or g.slots[j] is None:
        return ()
    first, second = g.level.modules[i], g.level.modules[j]
    source = g.circuit.signal_source
    nodes = g.circuit.nodes
    upstream = {source(nodes[p]) for p in first.pins[:-1]}
    # Only the two interchangeable inverters use A to break a tie before they're joined.
    # At Tide lock A always goes straight to the second gate.
    if second.pins[-1] in upstream or (g.number == 31 and source(nodes[second.pins[0]]) == "A" and "A" not in upstream):
        i, j = j, i
    y = 235 if g.level.open_gates else 242
    return (i, pg.Rect(955, y, 136, 54)), (j, pg.Rect(1111, y, 136, 54))


def relay_columns(m, rect):
    """Align the pin labels, values, hover targets and cursor in a single row."""
    x = rect.centerx
    return (x - 46, x + 46) if m.enable else (x - 49, x - 18, x + 50)


def relay_at(g, pos):
    """Each input traces its own source. The gate name and arrow select the output."""
    if getattr(g, "number", None) in PAIRED and g.can_frame:
        if (i := pair_lamp_at(g, pos)) is not None:
            return i, g.level.modules[i].pins[0]
        if FLIGHT.collidepoint(pos) and (link := flight_link(g)):
            return link
        if CARRY.collidepoint(pos) and (i := carry_gate(g)) is not None:
            return i, g.level.modules[i].pins[-1]
    if path := lamp_path_at(g, pos):
        a, k = g.level.modules[path.lamp].pins
        if path.reading.collidepoint(pos):
            if k in g.circuit.shared_return:
                return path.lamp, k
            if path.source:
                return path.source
        return path.lamp, a
    for i, pin, cell in nano_cells(g):
        if cell.collidepoint(pos) and g.can_frame:
            return i, pin
    for i, cell in launch_cells(g) or grove_cells(g):
        if cell.collidepoint(pos) and g.can_frame:
            return i, g.level.modules[i].pins[-1]
    for i, cell in relay_cells(g):
        if cell.collidepoint(pos) and g.can_frame:
            m = g.level.modules[i]
            for x, pin in zip(relay_columns(m, cell)[:-1], m.pins[:-1], strict=True):
                if abs(pos[0] - x) <= 15:
                    return i, pin
            return i, m.pins[-1]


def relay_link(g, cells):
    """A matching pair of bits alone does not mean the two chips are connected."""
    (first, _), (second, _) = cells
    out = g.level.modules[first].pins[-1]
    inputs = g.level.modules[second].pins[:-1]
    return next((pin for pin in inputs if g.circuit.signal_source(g.circuit.nodes[pin]) == out), None)


def missing_link(g, cells):
    """Only diagnose the link when the wiring fault is on one of the signal pins."""
    return (not g.circuit.gate_supply_faults
            and any(g.circuit.fault_hole == g.pins[p] for i, _ in cells for p in g.level.modules[i].pins)
            and relay_link(g, cells) is None)


def draw_relay(g):
    """Show separate input and output readings even if the enable connection is missing."""
    c = g.c
    cells = relay_cells(g)
    if not cells:
        return
    focus = relay_at(g, g.pointer)
    levels = g.live.levels if g.live else {}
    if g.number == 9:
        input_strip(c, g.number, levels, 955, cells[0][1].top - 26)
    elif g.number in INVERTER_PAIRS:
        # These three builds have exactly five cards. The sixth space holds the two conditions.
        draw_conditions(c, g.number, levels, 1103, 188)
    for i, rect in cells:
        m = g.level.modules[i]
        values, (power, returned) = gate_values(g, m)
        active = power and returned
        ink = MINT if active else FOAM
        focused = focus and focus[0] == i
        c.box(rect, "#103b36" if active else DEEP, GOLD if focused else ink)
        x, y = rect.center
        mid = x if m.enable else x + 14
        caption = m.op
        if not power:
            caption = f"No {m.power}"
        elif not returned:
            if m.enable:
                value = levels.get(m.enable)
                caption = f"EN = {value if value is not None else '?'}"
            else:
                caption = f"No {m.ground.replace('-', '−')}"
        center(c, caption, (mid, y - 12), 14, ink)
        for px, pin, bit in zip(relay_columns(m, rect), m.pins, values, strict=True):
            if focused and focus[1] == pin:
                pg.draw.rect(c.screen, GOLD, (px - 14, y - 23, 28, 46), 2, border_radius=3)
            center(c, pin, (px, y - 12), 14, WHITE)
            center(c, "?" if bit is None else bit, (px, y + 11), 16, TRACE[bit], True)
        if active:
            left, right = (x - 21, x + 25) if m.enable else (x, x + 31)
            pg.draw.line(c.screen, ink, (left, y + 11), (right - 3, y + 11), 3)
            pg.draw.polygon(c.screen, ink, ((right - 9, y + 5), (right, y + 11), (right - 9, y + 17)))
        else:
            center(c, "open", (mid, y + 11), 14, GOLD)
    y = cells[0][1].centery
    if link := relay_link(g, cells):
        bit = levels.get(link)
        pg.draw.polygon(c.screen, TRACE[bit], ((1096, y - 6), (1106, y), (1096, y + 6)))
    elif g.alert and g.indication and missing_link(g, cells):
        for dy in (-5, 5):
            pg.draw.line(c.screen, RED, (1096, y - dy), (1106, y + dy), 3)


def changing_lamp(g):
    """Polar orbit changes exactly one of the stored bits on each edge."""
    return 0 if g.bits["Q1"] != g.next_memory["Q1"] else 1


def flight_status(g, lamps):
    """Explain the next clock edge on a verified orbit or launch circuit."""
    if g.number not in PAIR_GOALS or g.circuit.error or g.circuit.bare_leds:
        return
    now = f"{g.memory_value(g.bits):02b}"
    after = f"{g.memory_value(g.next_memory):02b}"
    step = ORBIT.index(now)
    if g.number == 49:
        j = changing_lamp(g)
        lamp = lamps[j]
        action = "on" if after[j] == "1" else "off"
        return "orbit", step, f"Next Tick   •   {lamp.pins[0]} {fixture_name(lamp).lower()} {action}"
    enable = g.live.levels["E"]
    if g.bits["B"] or not g.bits["A"]:
        scene, reason = ("storm", "Storm") if g.bits["B"] else ("idle", "A off")
        action = "holds 00" if now == after else "resets to 00"
        return scene, 0, f"{reason} • E={enable} • Tick {action}"
    return "launch", step, f"Clear  •  E={enable}  •  Advance on Tick"


def flight_link(g, *, expanded=False):
    """Let a player follow the forecast to the changing lamp or the Nano's launch output."""
    if getattr(g, "number", None) not in PAIR_GOALS or not pair_window(g, behind_inspector=expanded):
        return
    pin = ("L1", "L0")[changing_lamp(g)] if g.number == 49 else "E"
    return next((i, pin) for i, m in enumerate(g.level.modules) if pin in m.pins)


def draw_flight(g, link):
    """Once wiring works, use the wire-count space to explain the next pair."""
    c = g.c
    _, pin = link
    scene, step, note = flight_status(g, ordered_lamps(g.level))
    hover = g.can_frame and FLIGHT.collidepoint(g.pointer)
    color = GOLD if scene == "storm" or hover else MINT
    c.box(FLIGHT, DEEP, color)
    c.screen.blit(flight_icon(scene, step), (FLIGHT.left + 4, FLIGHT.top + 9))
    c.text(note, FLIGHT.left + 44, FLIGHT.top + 3, 14, GOLD if scene == "storm" else WHITE, width=245)
    target = "E on the Nano" if pin == "E" else f"{pin} on the board"
    hint = f"Click to find {target}" if g.can_frame else target
    c.text(hint, FLIGHT.left + 44, FLIGHT.top + 22, 14, GOLD if hover else FOAM)


STATION_PINS = {5: ("M",), 22: ("M",), 24: ("F1", "F2"), 25: ("3", "6")}
STATION_ROWS = tuple(pg.Rect(1079, LAMP_WINDOW.top + j * 28, 165, 28) for j in range(2))
AMP_CELLS = tuple(pg.Rect(955 + j * 100, LAMP_WINDOW.top - 62, 92, 54) for j in range(3))


def divider_cells(g, bottom):
    """Give both ends of each identical resistor a distinct target under the shared card."""
    if g.number not in (5, 22) or bottom > 218 or g.circuit.short:
        return ()
    pairs = [m.pins for m in g.level.modules if m.ohms]
    width = 296 // len(pairs)
    return tuple((pins, pg.Rect(955 + j * width, 242, width - 4, 54)) for j, pins in enumerate(pairs))


def draw_divider(g, cells):
    c = g.c
    drops = divider_drops(g.circuit)
    center(c, "Voltage across each resistor", (1101, 230), 14, FOAM)
    for pins, area in cells:
        label, ink = "–", FOAM
        if pins in drops:
            a, b = pins
            if g.circuit.nodes[a] == g.circuit.nodes[b]:
                label, ink = "Bypass", RED
            elif drops[pins] is None:
                label, ink = "OPEN", GOLD
            else:
                label = f"{drops[pins]:.2f} V"
                ink = MINT if drops[pins] > .005 else FOAM
        c.box(area, DEEP, ink if pins in drops else "#456383")
        for j, pin in enumerate(pins):
            x = lamp_cell(area, 2, j).centerx
            center(c, pin, (x, area.centery - 11), 14, WHITE if pins in drops else FOAM)
        center(c, label, (area.centerx, area.centery + 11), 15, ink)


@dataclass(frozen=True)
class StationTarget:
    """The actual contact behind a picture, fixed reading or hand probe."""
    area: pg.Rect
    hole: tuple
    label: str
    owner: tuple | None


def station_target(g, pos, bottom):
    """Follow the physical socket even if two readings match or a probe is floating."""
    if (g.number not in STATION_PINS or not g.can_frame or g.circuit.short
            or monitor_area(g, bottom) != LAMP_WINDOW):
        return

    def target(area, contact, label=None):
        h = g.pins.get(contact) if isinstance(contact, str) else contact
        if h is None:
            return
        owner = next(((i, p) for i, m in enumerate(g.level.modules) for p in m.terminals
                      if g.pins.get(p) == h), None)
        return StationTarget(area, h, label or f"Pin {contact}", owner)

    for pins, area in divider_cells(g, bottom):
        if area.collidepoint(pos):
            return target(area, pins[int(pos[0] >= area.centerx)])
    if g.number == 25 and bottom <= 234:
        for pin, area in zip(("7", "4", "6"), AMP_CELLS, strict=True):
            if area.collidepoint(pos):
                return target(area, pin, "Feedback at 6" if pin == "6" else None)
    if not LAMP_WINDOW.collidepoint(pos):
        return
    # The picture always refers to the instrument's own contacts. The two
    # numbers can switch to a different pair when the player moves the tips.
    pins = STATION_PINS[g.number]
    scene = pg.Rect(LAMP_WINDOW.left, LAMP_WINDOW.top, 124, LAMP_WINDOW.h)
    for j, pin in enumerate(pins):
        area = lamp_cell(scene, len(pins), j)
        if area.collidepoint(pos):
            return target(area, pin)
    if g.tips is not None:
        contacts = g.tips
    elif g.probe_index:
        probe = g.probes[g.probe_index]
        contacts = (probe.red, probe.black)
    else:
        contacts = pins
    for j, contact in enumerate(contacts):
        if STATION_ROWS[j].collidepoint(pos):
            label = ("Red", "Black")[j] if g.tips is not None or g.probe_index else None
            return target(STATION_ROWS[j], contact, label)


def station_data(g):
    """Keep the tiny gauges on their own terminals while a player explores other holes."""
    leads = g.lab_leads[0 if g.number in (5, 22) else 1]
    levels, names, pair = station_values(g.number, leads)
    if g.circuit.short:
        return levels, (("Supply", "SHORT"), ("Meter", "—"))
    if g.tips is not None:
        if not g.tips:
            return levels, (("Red", "First"), ("Black", "Second"))
        if len(g.tips) == 1:
            red = tip_to_ground(g.circuit, g.tips[0])
            value = "OPEN" if red is None else f"{round(red[0], 2) or 0:.2f} V"
            return levels, (("Red", value), ("Black", "Next" if red is not None else "—"))
        names, pair = ("Red", "Black"), g.hand_leads
    elif g.probe_index:
        names, pair = ("Red", "Black"), g.lab_leads[g.probe_index] or (None, None)
    if g.tips is None and g.number in (24, 25) and STATION_PINS[g.number][0] not in g.pins:
        return levels, tuple((name, "–") for name in names)
    rows = tuple((name, "OPEN" if v is None else f"{round(v[0], 2) or 0:.2f} V") for name, v in zip(names, pair))
    return levels, rows


def amplifier_monitor(g, y):
    """Report each actual connection, including ground on 4 or feedback into the wrong input."""
    c, amp = g.c, g.amplifier
    if g.circuit.short or "6" not in g.pins:
        note = "Check the power leads." if g.circuit.short else "Place the op-amp to check its leads."
        center(c, note, (1101, y), 15, GOLD if g.circuit.short else FOAM)
        return
    rail = {"+": "+5 V", "-": "0 V", "Z": "−5 V", None: None}
    loop = {(): None, ("2",): "6 to 2", ("3",): "6 to 3", ("2", "3"): "Both"}
    values = rail[amp.positive], rail[amp.negative], loop[amp.feedback]
    for i, (label, value, ok) in enumerate(zip(("Pin 7", "Pin 4", "Feedback"), values, amp.paths)):
        area = AMP_CELLS[i]
        x = area.centerx
        ink = MINT if ok else RED if value else FOAM
        c.box(area, DEEP, ink if value else "#456383")
        center(c, label, (x, y - 12), 14, WHITE)
        if ok:
            pg.draw.lines(c.screen, ink, False, ((x - 35, y + 9), (x - 31, y + 13), (x - 24, y + 4)), 3)
        elif value:
            for side in (-1, 1):
                pg.draw.line(c.screen, ink, (x - 34, y + 10 + side * 5), (x - 24, y + 10 - side * 5), 3)
        center(c, value or ("No rail" if i < 2 else "No loop"), (x + (8 if value else 0), y + 10), 15, ink)


def draw_station(g, y):
    """Show the two values behind a signed reading or the apparatus and its target."""
    c = g.c
    levels, rows = station_data(g)
    working = not g.circuit.error
    frame = int(g.now * 4) % 8 if working else 0
    sprite = station(g.number, working, levels, frame, bypass=g.bridge_bypass)
    c.screen.blit(sprite, sprite.get_rect(center=(1017, y)))
    c.box(STATION_ROWS[0].union(STATION_ROWS[1]), DEEP)
    for i, (name, value) in enumerate(rows):
        row = STATION_ROWS[i].centery
        tint = FOAM
        if name in ("Red", "Black"):
            tint = "#ffaca8" if i == 0 else FOAM
            pg.draw.circle(c.screen, tint, (1091, row), 7)
            pg.draw.circle(c.screen, "#bd3441" if i == 0 else "#0c1023", (1091, row), 6)
            c.box((1087, row - 1, 8, 2), WHITE)
            if i == 0:
                c.box((1090, row - 4, 2, 8), WHITE)
        c.text(name, 1104, row - 9, 15, tint)
        color = GOLD if value == "OPEN" else RED if value == "SHORT" else MINT
        center(c, value, (1198, row), 16, color)


def monitor(g, bottom, focus=None, contact=None):
    """Pair each world object with its named live signal, even on a zoomed board."""
    area = monitor_area(g, bottom)
    if not area:
        return
    if g.number == optical_bench.STOP:
        lamp, = ordered_lamps(g.level)
        optical_bench.draw(g.c, area, g.circuit, focused=lamp is focus)
        return
    if (i := carry_gate(g)) is not None:
        draw_carry(g, i)
    if g.number == radio_scanner.STOP:
        lamp, = ordered_lamps(g.level)
        radio_scanner.draw_live(g.c, g, area, focus=lamp is focus)
        return
    if g.number == sensor_sampler.STOP:
        lamp, = ordered_lamps(g.level)
        sensor_sampler.draw_live(g.c, g, area, focus=lamp is focus)
        return
    if g.number in PAIRED and area.height > LAMP_WINDOW.height:
        compare_pair(g, scene_lamps(g.level, g.number), focus, area)
        return
    if area.size == TICK_WINDOW.size:
        lamp, = ordered_lamps(g.level)
        compare_tick(g, lamp, lamp is focus, area)
        return
    c = g.c
    y = area.centery
    c.box(area.inflate(4, 4), DEEP, g.coast.accent)
    c.screen.blit(horizon(region(g.number), g.number), area)
    lamps = scene_lamps(g.level, g.number)
    draw_relay(g)
    draw_lamp_paths(g)
    if g.number in COVE:
        draw_nano(g, contact)
    if g.number == 16 and lamps:
        draw_pump(g, area)
        if lamps[0] is focus:
            pg.draw.rect(c.screen, GOLD, pump_cell(area), 2)
        return
    if g.number == 9 and lamps and not g.installing:
        draw_extractor(g, area)
        if lamps[0] is focus:
            pg.draw.rect(c.screen, GOLD, area.clip((area.x + 105, area.y, area.width, area.height)), 2)
        return
    if g.number == message_receiver.STOP and lamps and not g.installing:
        message_receiver.draw_live(g, area, lamps[0] is focus)
        return
    if g.number == 30 and lamps and not g.installing:
        hydrophone_station.display(g, area)
        if lamps[0] is focus:
            pg.draw.rect(c.screen, GOLD, area, 2)
        return
    if g.number in (12, 34) and g.inspected_gate is None and g.mode == "play" and not g.installing:
        watch_strip(g, 252 if g.number == 12 else 279)
        if g.number == 12:
            draw_outputs(g, launch_cells(g))
            feeder_station.display(g, area)
            if lamps[0] is focus:
                pg.draw.rect(c.screen, GOLD, area, 2)
            return
    if g.number in (37, 14) and bottom <= 234:
        if (g.number == 37 and not g.extra_gates and g.mode == "play" and not g.installing
                and g.inspected_gate is None and not g.circuit.short):
            draw_votes(g)
        draw_outputs(g, grove_cells(g))
    if g.number == 25 and bottom <= area.top - 65:
        amplifier_monitor(g, area.top - 35)
    if not lamps:
        if cells := divider_cells(g, bottom):
            draw_divider(g, cells)
        draw_station(g, y)
        if target := station_target(g, g.pointer, bottom):
            pg.draw.rect(c.screen, GOLD, target.area, 2)
        return
    for j, m in enumerate(lamps):
        pin = m.pins[0]
        art = icon_state(g, m)
        lit = art[0]
        x = 999 + j * 146 if len(lamps) == 2 else 1023
        state = "ON" if lit else "OFF"
        if m.fixture == "dock":
            state = "DOWN" if lit else "UP"
        if pin not in g.pins:
            state = "–"
        elif g.circuit.short or pin in (g.live or g.circuit).unprotected:
            state = "!"
        elif g.live and g.live.actual[g.level.outputs.index(pin)] == "?":
            state = "?"
        img = pixel_part(m, art, 3)
        bob = round(sin(g.now * 3 + j * 2)) if lit and m.fixture != "dock" else 0
        c.screen.blit(img, img.get_rect(center=(x, y + bob)))
        color = RED if state == "!" else GOLD if lit else FOAM
        if len(lamps) == 2:
            c.box((x + 44, y - 21, 51, 42), DEEP)
            name = f"{m.fixture[0].upper()} {pin}" if g.number == 20 else pin
            center(c, name, (x + 69, y - 10), 14, WHITE)
            center(c, state, (x + 69, y + 9), 15, color, True)
        else:
            c.box((1081, y - 20, 153, 40), DEEP)
            if lit and m.fixture in ("coral", "reef") and g.branch_picture:
                center(c, f"{pin}   {state}", (1157, y - 9), 15, color, True)
                count = len(g.branch_picture[0].lanes)
                center(c, "1 path" if count == 1 else "2 paths", (1157, y + 10), 15, WHITE)
            else:
                center(c, f"{pin}   {state}", (1157, y), 16, color, True)
        if m is focus:
            pg.draw.rect(c.screen, GOLD, lamp_cell(area, len(lamps), j), 2)
