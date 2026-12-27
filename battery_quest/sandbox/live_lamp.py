"""Read the player's LED path in Guide view, including an output used as the return."""

from collections import defaultdict
from functools import lru_cache
from typing import NamedTuple

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.common.wiring import Connections, strip
from battery_quest.island import switch_control
from battery_quest.island.gate_display import TRACE
from battery_quest.island.island_art import DEEP, FOAM, center
from battery_quest.island.island_levels import Module, switch
from battery_quest.island.island_parts import pixel_part
from battery_quest.sandbox.sandbox_circuit import Caution, SandboxCircuit


class Path(NamedTuple):
    left: tuple[str, int]
    parts: tuple[Module, ...]
    right: tuple[str, int]
    lit: bool
    opened: bool

    @property
    def caption(self):
        if self.opened:
            return "Off · Switch is open"
        if self.lit:
            return "On · Current flows"
        if self.left[1] == self.right[1]:
            return f"Off · Both ends at {5 * self.left[1]} V"
        return "Off · Voltage reversed"


class Indicators(NamedTuple):
    parts: tuple[Module, ...]
    active: frozenset[str]
    caption: str


def series_path(circuit, lamp):
    """Walk outward from A and K to the first drivers. Never pick a route at a fork."""
    # The solver joins a closed switch. Keep its two ends distinct here so
    # the drawing can put the contact in the right place, even on the return.
    jumpers = Connections()
    for a, b in circuit.wires:
        jumpers.join(strip(a), strip(b))
    nodes = {p: jumpers.root(strip(h)) for p, h in circuit.pins.items()}
    drivers = {nodes[p]: p for p in circuit.sources.values()}
    edges = defaultdict(list)
    for part in circuit.parts:
        if part.is_button:
            continue
        a, b = (nodes[p] for p in part.pins)
        edges[a].append((part, b))
        edges[b].append((part, a))

    seen = set()
    ends, parts = [], [lamp]
    for i, pin in enumerate(lamp.pins):
        previous, node = lamp, nodes[pin]
        while node not in drivers:
            if node in seen or len(edges[node]) != 2 or len(parts) == 3:
                return
            seen.add(node)
            a, b = edges[node]
            previous, node = b if a[0] == previous else a
            parts.insert(len(parts) if i else 0, previous)
        driver = drivers[node]
        ends.append((driver, circuit.rows[0].levels[driver]))
    left, right = ends
    if left[0] == right[0] or left[0] == "-" or right[0] == "+" or not any(p.ohms for p in parts):
        return
    opened = switch in parts and circuit.switch_open
    lit = lamp.pins[0] in circuit.lit
    if lit == (not opened and left[1] > right[1]):
        return Path(left, tuple(parts), right, lit, opened)


def caution(circuit):
    """Check other input settings before encouraging a change, as Run does."""
    if circuit.switch_open:
        closed = SandboxCircuit(circuit.lesson, circuit.pins, circuit.wires, bits=circuit.inputs, _preview=True)
        if closed.short:
            rails = closed.nodes["+"] == closed.nodes["-"]
            return Caution("Keep it open", "Closing joins + and −." if rails else "Two sources would meet.")
        if closed.bare_leds or closed.unsafe_setting():
            return Caution("Keep it open", "An LED path skips the resistor.")
        if closed.error:
            return Caution("Keep it open", "Run to check the wiring.")
    if risk := circuit.unsafe_setting():
        return Caution(f"Check LED {risk[0]}", "Which path skips the resistor?")


@lru_cache(maxsize=1)
def describe(circuit):
    """Read once per solved snapshot. A bank of lights makes no claims about shared wires."""
    if circuit.blocks or circuit.error or circuit.first_lamp or circuit.led_hint:
        return
    if warning := caution(circuit):
        return warning
    lamps = tuple(m for m in circuit.parts if m.led)
    if not lamps:
        if circuit.inputs and "S1" not in circuit.pins:
            buttons = tuple(m for m in circuit.parts if m.is_button)
            active = frozenset(p for p, value in circuit.inputs.items() if value)
            caption = "0 is 0 V · 1 is 5 V" if len(buttons) > 1 else f"Click {buttons[0].pins[0]}. What changes?"
            return Indicators(buttons, active, caption)
        return
    if len(lamps) == 1 and (path := series_path(circuit, lamps[0])):
        return path
    if not circuit.lit and (gap := circuit.open_led_end()):
        caption = f"Where does {gap[0]} lead?"
    elif len(lamps) > 1:
        caption = f"{len(circuit.lit)} of {len(lamps)} LEDs on"
        hidden = circuit.lit.difference(m.pins[0] for m in lamps[:4])
        if len(hidden) == 1:
            caption += f" · {min(hidden)} on"
        elif hidden:
            caption = f"{len(circuit.lit)} lit · {len(hidden)} out of view"
    else:
        caption = "Try measuring the LED." if circuit.lit else "Is the path complete?"
    return Indicators(lamps, frozenset(circuit.lit), caption)


def read(g):
    if g.mode == "play" and g.tips is None and not g.input_pause and not g.alert and not g.indication:
        return describe(g.circuit)


def draw_path(c, path, age):
    for x, (name, bit) in ((981, path.left), (1221, path.right)):
        color = TRACE[bit]
        label = {"+": "+", "-": "−"}.get(name, f"{name}={bit}")
        c.box((x - 29, 452, 58, 56), DEEP, color)
        center(c, label, (x, 466), 22, color)
        center(c, f"{5 * bit} V", (x, 493), 22)

    wire = GOLD if path.lit else FOAM
    c.box((1010, 477, 182, 5), wire)
    # Leave room for the lit lens and its four rays, even at either end.
    start = 1010
    for part in path.parts:
        width = 91 if len(path.parts) == 2 else 76 if part.led else 53
        x = start + width // 2
        start += width
        if part == switch:
            c.box((x - 14, 477, 28, 5), DEEP)
            switch_control.contact(c, x - 14, 479, path.opened, False, False)
        else:
            sprite = pixel_part(part, (int(path.lit),), 2) if part.led else pixel_part(part)
            c.screen.blit(sprite, sprite.get_rect(center=(x, 479)))
    if path.lit:
        x = 1021 + round(160 * min(age / .55, 1))
        c.box((1010, 505, x - 1018, 3), MINT)
        pg.draw.polygon(c.screen, MINT, ((x - 9, 500), (x + 1, 506), (x - 9, 512)))


def draw(c, reading):
    age = 1 if c.reduced_motion else c.animation_time - c.menu.motion(c, ("lamp-path", reading), 1).start
    if isinstance(reading, Path):
        draw_path(c, reading, age)
    elif len(reading.parts) == 1:
        part, = reading.parts
        pin = part.pins[0]
        bit = int(pin in reading.active)
        c.box((952, 452, 298, 58), DEEP)
        sprite = pixel_part(part, (bit,), 3)
        c.screen.blit(sprite, sprite.get_rect(center=(1006, 480)))
        if part.is_button:
            center(c, f"{pin} = {bit}", (1102, 480), 28, TRACE[bit])
            pg.draw.polygon(c.screen, FOAM, ((1154, 471), (1166, 480), (1154, 489)))
            center(c, f"{5 * bit} V", (1207, 480), 27)
        else:
            center(c, f"LED {pin}  {'on' if bit else 'off'}", (1150, 480), 28, MINT if bit else FOAM)
        if age < .35:
            c.box((1056, 506, round(188 * (1 - age / .35)), 3), FOAM)
    else:
        visible = reading.parts[:4]
        for i, part in enumerate(visible):
            x = 1101 + (2 * i + 1 - len(visible)) * 37
            pin = part.pins[0]
            bit = int(pin in reading.active)
            sprite = pixel_part(part, (bit,), 2)
            c.screen.blit(sprite, sprite.get_rect(center=(x, 470)))
            label = f"{pin} {5 * bit} V" if part.is_button else f"{pin} {'on' if bit else 'off'}"
            color = TRACE[bit] if part.is_button else MINT if bit else FOAM
            board_text.show(c, (x - 36, 489, 72, 24), label, color, 21, centered=True)
            if bit and age < .35:
                pg.draw.circle(c.screen, color, (x, 470), 18 + round(5 * age), 2)
    board_text.show(c, (952, 513, 298, 27), reading.caption, WHITE, 23, centered=True)
