"""Trace two-terminal DC branches between powered nodes and a return."""

from collections import defaultdict
from dataclasses import dataclass, replace

from calculations import (
    ohms_law_current_ma,
    series_resistance_ohms,
    series_voltage_drop_v,
    voltage_divider_v,
    voltage_headroom_v,
)

LED_COLORS = {
    "led": ("#713d3d", "#ed6252"),
    "green_led": ("#405d4b", "#6edb7e"),
    "yellow_led": ("#856732", "#ffd84c"),
    "blue_led": ("#334e8d", "#519fff"),
    "white_led": ("#a9b2b8", "#fffefa"),
    "ir_led": ("#45395c", "#b795ef"),
}
LEDS = LED_COLORS.keys()
DISCRETE = LEDS | {"resistor"}


@dataclass(frozen=True)
class Branch:
    """Describe a series path with its total resistance and LED voltage drop."""

    source: tuple
    members: tuple
    leds: tuple
    resistance: float
    forward_v: float
    off: bool = False

    def voltage_issue(self, voltage):
        """Describe the same forward-voltage limit on the board and in Run test."""
        if len(self.leds) == 1:
            needs = f"{self.leds[0]} needs more than {self.forward_v:g} V."
        else:
            needs = f"{', '.join(self.leds)} need more than {self.forward_v:g} V in series."
        return f"{needs} Driver supplies {voltage:g} V."

    def active_duty(self, board):
        """Use the duty of the least active LED for the whole series path."""
        return min((board[ref].profile.duty for ref in self.leds), default=1)

    def loads(self, board, voltage, *, supply_control=None):
        """Allocate the shared branch current and individual voltage drops to parts."""
        if self.off:
            return {
                ref: replace(
                    board[ref].profile.component(f"{ref} {board[ref].label}"), active_ma=0, sleep_ma=0
                )
                for ref in self.members
            }
        profiles = [board[r].profile for r in self.leds]
        headroom = voltage_headroom_v(voltage, self.forward_v)
        if headroom <= 0:
            if len(self.leds) > 1:
                remedy = "Use separate branches or a suitable supply."
            elif supply_control:
                remedy = f"Check the output in {supply_control}."
            else:
                remedy = "Check the driver or use a suitable supply."
            raise ValueError(f"{self.voltage_issue(voltage)} {remedy}")
        if self.resistance:
            active = ohms_law_current_ma(headroom, self.resistance)
        else:
            active = min(p.active_ma for p in profiles)
        sleep = min((p.sleep_ma for p in profiles), default=0)
        duty = self.active_duty(board)
        loads = {}
        for ref in self.members:
            socket = board[ref]
            p = socket.profile
            drop = p.forward_v or 1.9
            if p.art == "resistor":
                drop = voltage_divider_v(headroom, p.ohms, self.resistance)
            if not self.resistance and ref == self.leds[0]:
                # Attribute the implicit current limiter's voltage drop to the first LED.
                drop = series_voltage_drop_v((drop, headroom))
            component = p.component(f"{ref} {socket.label}")
            loads[ref] = replace(component, active_ma=active, sleep_ma=sleep, duty=duty, rail_v=drop)
        return loads


def resolve_branches(board, nets):
    """Resolve conducting branches and identify reversed LEDs in complete supply paths."""
    # Each edge records polarity in the direction of traversal. Resistors are reversible.
    edges = defaultdict(list)
    for r, socket in board.items():
        art = getattr(socket.profile, "art", "")
        if art not in DISCRETE:
            continue
        (_, a), (_, b) = nets.terminals[r]
        edges[a].append((r, b, 1))
        edges[b].append((r, a, -1))
    branches, used, reversed_led_for = [], set(), {}
    boundaries = set(nets.drives) | {nets.ground}
    for start in nets.drives:
        for edge in edges[start]:
            path = trace(edges, edge, boundaries)
            if not path or path[0][0] in used:
                continue
            end = path[-1][1]
            sink = start in nets.outputs and (end in nets.gpios or end in nets.logic_outputs)
            if end != nets.ground and not sink:
                continue
            leds = tuple(r for r, _, _ in path if board[r].profile.art in LEDS)
            refs = tuple(r for r, _, _ in path)
            vf = series_voltage_drop_v(board[r].profile.forward_v or 1.9 for r in leds)
            reversed_led = next((r for r, _, sign in path if sign < 0 and r in leds), None)
            if reversed_led:
                voltage = nets.voltages.get(start, 0)
                if (end == nets.ground and voltage > vf
                        and not (nets.shorted or nets.parallel_sources)):
                    for r in refs:
                        reversed_led_for.setdefault(r, reversed_led)
                continue
            resistance = series_resistance_ohms(board[r].profile.ohms for r in refs)
            # A low output to GND or a high output to VCC is connected but draws no current.
            off = nets.drives[start] == 0 or nets.logic_outputs.get(end, 0) > 0
            branches.append(Branch(start, refs, leds, resistance, vf, off))
            used.update(refs)
    return branches, used, {
        ref: led for ref, led in reversed_led_for.items() if ref not in used and led not in used
    }


def trace(edges, edge, boundaries):
    """Follow a series chain to a boundary, rejecting forks and cycles."""
    path, visited = [], set()
    while edge[0] not in visited:
        ref, dest, _ = edge
        path.append(edge)
        visited.add(ref)
        if dest in boundaries:
            return path
        if len(edges[dest]) != 2:
            break
        edge = next((e for e in edges[dest] if e[0] != ref), edge)
    return []
