"""Trace two-terminal DC branches between powered nodes and a return."""

from collections import defaultdict
from dataclasses import dataclass, replace

LEDS = {"led", "green_led"}
DISCRETE = LEDS | {"resistor"}


@dataclass(frozen=True)
class Branch:
    source: tuple
    members: tuple
    leds: tuple
    resistance: float
    forward_v: float

    def loads(self, board, voltage, scenario):
        profiles = [board[r].profile for r in self.leds]
        if self.forward_v >= voltage:
            raise ValueError(
                f"{', '.join(self.leds)} need more than {self.forward_v:g} V together. "
                f"The driver supplies {voltage:g} V. Use separate branches or a suitable supply."
            )
        headroom = voltage - self.forward_v
        active = headroom * 1000 / self.resistance if self.resistance else min(p.active_ma for p in profiles)
        sleep = min((p.sleep_ma for p in profiles), default=0)
        duties = [p.schedules("branch")[scenario].duty for p in profiles]
        duty = min(duties, default=1)
        loads = {}
        for ref in self.members:
            socket = board[ref]
            p = socket.profile
            drop = p.forward_v or 1.9
            if p.art == "resistor":
                drop = headroom * p.ohms / self.resistance
            if not self.resistance and ref == self.leds[0]:
                drop += headroom  # Include the implicit current limiter's dissipation.
            component = p.schedules(f"{ref} {socket.label}")[scenario]
            loads[ref] = replace(component, active_ma=active, sleep_ma=sleep, duty=duty, rail_v=drop)
        return loads


def resolve_branches(board, nets):
    # Each edge records polarity in the direction of traversal. Resistors are reversible.
    edges = defaultdict(list)
    for r, socket in board.items():
        art = getattr(socket.profile, "art", "")
        if art not in DISCRETE:
            continue
        (_, a), (_, b) = nets.terminals[r]
        edges[a].append((r, b, 1))
        edges[b].append((r, a, -1))
    branches, used = [], set()
    boundaries = set(nets.drives) | {nets.ground}
    for start in nets.drives:
        for edge in edges[start]:
            path = trace(edges, edge, boundaries)
            if not path or path[0][0] in used:
                continue
            end = path[-1][1]
            if end != nets.ground and not (start in nets.outputs and end in nets.gpios):
                continue
            leds = tuple(r for r, _, _ in path if board[r].profile.art in LEDS)
            if any(sign < 0 for r, _, sign in path if r in leds):
                continue
            refs = tuple(r for r, _, _ in path)
            resistance = sum(board[r].profile.ohms for r in refs)
            vf = sum(board[r].profile.forward_v or 1.9 for r in leds)
            branches.append(Branch(start, refs, leds, resistance, vf))
            used.update(refs)
    return branches, used


def trace(edges, edge, boundaries):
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
