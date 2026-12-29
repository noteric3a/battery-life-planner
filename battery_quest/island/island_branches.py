"""Compare a player's working lamp paths with the series and parallel goals on the pier."""

from dataclasses import dataclass
from functools import cache, partial

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.common.wiring import normalized_wire, strip
from battery_quest.island import drawing_motion
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_circuit import Circuit
from battery_quest.island.island_flow import lamp_routes
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_levels import Module
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_pulse import along, arc_lengths
from battery_quest.island.island_trials import experiment_key


@dataclass(frozen=True)
class Diagram:
    """Draw common parts once, on the correct side of the fork."""

    lanes: tuple
    before: tuple = ()
    after: tuple = ()

    @property
    def components(self):
        return self.before + sum(self.lanes, ()) + self.after

    def conducting(self, opened):
        """A break on the common run stops both paths. A branch break only stops its own."""
        return tuple(opened.isdisjoint(self.before + lane + self.after) for lane in self.lanes)

    def side_lights(self, opened=frozenset()):
        """Keep a surviving right branch on the same side after the left one is unplugged."""
        live = self.conducting(opened)
        if len(live) == 2:
            return live
        coral = any(p.fixture == "coral" for p in self.components)
        left, right = ("R1", "T1") if coral else ("T1", "U1")
        pins = {p.pins[0] for p in self.components if p.ohms}
        if right in pins and left not in pins:
            return False, live[0]
        return live[0], False

    def resistance(self, opened=frozenset()):
        """Return the combined resistance of the active paths."""
        live = self.conducting(opened)
        if not any(live):
            return None
        common = sum(p.ohms for p in self.before + self.after if p.ohms)
        branches = [sum(p.ohms for p in lane if p.ohms)
                    for lane, on in zip(self.lanes, live, strict=True) if on]
        parallel = 1 / sum(1 / value for value in branches) if all(branches) else 0
        return common + parallel

    def caption(self, number, opened=frozenset()):
        if number != 4:
            resistance = self.resistance(opened)
            return "No path" if resistance is None else f"{round(resistance, 2):g} Ω"
        live = self.conducting(opened)
        if not any(live):
            return "No path"
        if self.before or self.after:
            return "Shared"
        return "2 paths" if all(live) and len(live) == 2 else "1 path"


@dataclass(frozen=True)
class BuoyBanks:
    """The checked resistors and checked buoys share one junction between two forks."""

    first: Diagram
    second: Diagram

    @property
    def components(self):
        return self.first.components + self.second.components

    def lit(self, opened):
        return any(self.first.conducting(opened)) and any(self.second.conducting(opened))

    def caption(self, _number, opened=frozenset()):
        return "Both lit" if self.lit(opened) else "Both dark"


def buoy_banks(circuit):
    """Recognize only the fully connected resistor pair feeding a shared pair of buoys."""
    if circuit.fault_wire or circuit.bare_leds or len(circuit.lit) != 2:
        return
    lamps = tuple(p for p in circuit.parts if p.led)
    resistors = tuple(p for p in circuit.parts if p.ohms)
    if len(lamps) != 2 or len(resistors) != 2:
        return
    nodes = circuit.nodes
    a, k = (nodes[p] for p in lamps[0].pins)
    if (a, k) != tuple(nodes[p] for p in lamps[1].pins):
        return
    positive, negative = nodes["+"], nodes["-"]
    if a == positive and k not in (positive, negative):
        resistor_ends = {k, negative}
        ordered = lamps, resistors
    elif k == negative and a not in (positive, negative):
        resistor_ends = {positive, a}
        ordered = resistors, lamps
    else:
        return
    if all({nodes[p] for p in part.pins} == resistor_ends for part in resistors):
        return BuoyBanks(*(Diagram(tuple((part,) for part in bank)) for bank in ordered))


def measured_paths(circuit):
    """Recognize a conducting chain or one split. Leave out disconnected components."""
    routes = lamp_routes(circuit)
    if len(routes) not in (1, 2) or any(not any(p.led for p in path) for path in routes):
        return
    before, after = (), ()
    if len(routes) == 2:
        a, b = routes
        while a and b and a[0] == b[0]:
            before += a[:1]
            a, b = a[1:], b[1:]
        while a and b and a[-1] == b[-1]:
            after = a[-1:] + after
            a, b = a[:-1], b[:-1]
        if not a or not b:
            return
        routes = a, b
    picture = Diagram(routes, before, after)
    if len(picture.components) == len(set(picture.components)):
        return picture


def fork_goal(number, circuit, actual):
    """Split at the first branch resistor, leaving the lamp and any shared 100 Ω in order."""
    pair = tuple(p for p in circuit.lesson.modules if p.ohms and (number == 6 or p.ohms != 100))
    parts = actual.components
    first = next(i for i, part in enumerate(parts) if part in pair)
    return Diagram(tuple((p,) for p in pair), parts[:first], tuple(p for p in parts[first:] if p not in pair))


def branch_picture(number, circuit):
    """Compare a protected attempt with the goal once the lamp is on."""
    if number not in (1, 2, 4, 6, 21) or len(circuit.parts) != len(circuit.lesson.modules):
        return
    if number == 4 and (banks := buoy_banks(circuit)):
        return banks, None
    actual = measured_paths(circuit)
    if not actual:
        return
    if len(actual.components) != len(circuit.parts):
        # The damaged reef still glows through one branch. Only compare the
        # surviving path if adding the other branch could complete the task.
        if (number in (6, 21) and len(actual.lanes) == 1 and
                len(actual.components) + 1 == len(circuit.parts) and circuit.open_groups(circuit.nodes)):
            return actual, fork_goal(number, circuit, actual)
        return
    if not circuit.error:
        return actual, None
    if circuit.fault_wire:
        return
    resistors = tuple(p for p in actual.components if p.ohms)
    lights = tuple(p for p in actual.components if p.led)
    pair = len(actual.lanes) == 2 and all(len(lane) == 1 and lane[0].ohms for lane in actual.lanes)
    if number == 2 and pair:
        goal = Diagram((actual.components,))
    elif number in (6, 21) and (len(actual.lanes) == 1 or pair):
        goal = fork_goal(number, circuit, actual)
    elif number == 4 and (len(actual.lanes) == 1 or all(len(lane) == 1 and lane[0].led for lane in actual.lanes)):
        # A split can leave the lamp before its resistor on either branch.
        # Show the order the player will keep when moving the middle wire.
        first, second = actual.components[:2], actual.components[2:]
        if len(actual.lanes) == 1 and sum(bool(part.led) for part in first) == 1:
            goal = Diagram((first, second))
        else:
            goal = Diagram(tuple(zip(resistors, lights, strict=True)))
    else:
        return
    return actual, goal


def first_path(number, circuit):
    """Show one protected lamp and one resistor before the whole build works."""
    if number not in (2, 4) or not circuit.error or len(circuit.lit) != 1 or circuit.bare_leds:
        return
    route = measured_paths(circuit)
    if not route or len(route.components) != 2 or not any(p.ohms for p in route.components):
        return
    if number == 4:
        # Missing parts have their own free terminals. Do not congratulate a
        # shared junction that would have to be cut to finish the second buoy.
        nodes = {pin: circuit.nodes.get(pin, ("empty", pin)) for pin in circuit.lesson.pins}
        if not circuit.open_groups(nodes):
            return
    return route


def safe_passage_preview(circuit, start, end):
    """Read the resistance if this wire would light the lamp using only one resistor."""
    if (circuit.lesson is not ALL_LEVELS[2] or circuit.short or circuit.lit or not (start and end)
            or len(circuit.parts) != len(circuit.lesson.modules)):
        return
    proposed = {circuit.net(start), circuit.net(end)}
    if len(proposed) != 2 or not proposed.issubset(circuit.nodes.values()):
        return
    wires = (*circuit.wires, normalized_wire(start, end))
    trial = Circuit(circuit.lesson, circuit.pins, wires)
    if not trial.fault_wire and (route := first_path(2, trial)):
        return sum(part.ohms for part in route.components)


def series_reading(led, ohms):
    """Return the resistor drop in volts and current in mA for this 5 V series loop."""
    drop = 5 - led.profile.forward_v
    return drop, 1000 * drop / ohms


def insertion_wire(circuit, route):
    """Find a gap for the loose resistor without disturbing either power rail."""
    if not route or circuit.fault_wire:
        return
    free = next((m for m in circuit.parts if m.ohms and m not in route.components), None)
    if not free or any(circuit.pin_counts[circuit.nodes[p]] != 1 for p in free.pins):
        return
    a, b = (circuit.pins[p] for p in free.pins)
    rails = circuit.nodes["+"], circuit.nodes["-"]
    for wire in circuit.wires:
        left, right = wire
        if circuit.net(left) in rails:
            continue
        # Only suggest a cut when inserting the part there would actually work.
        proposed = [w for w in circuit.wires if w != wire]
        proposed.extend((normalized_wire(left, a), normalized_wire(right, b)))
        trial = Circuit(circuit.lesson, circuit.pins, proposed)
        if not trial.error and not trial.bare_leds:
            return wire, free


@dataclass(frozen=True)
class PierRepair:
    wire: tuple
    end: tuple
    message: str
    split: tuple = ()
    insert: Module | None = None
    recovered: frozenset | None = None


def buoy_split(circuit):
    """Prove that redirecting the middle jumper leaves one resistor on each buoy."""
    if len(circuit.lit) != 2 or not circuit.single_chain():
        return
    routes = lamp_routes(circuit)
    if len(routes) != 1 or len(routes[0]) != 4:
        return
    _, left, right, _ = routes[0]
    a, b = next((a, b) for a in left.pins for b in right.pins if circuit.nodes[a] == circuit.nodes[b])
    contacts = strip(circuit.pins[a]), strip(circuit.pins[b])
    for wire in circuit.wires:
        if set(map(strip, wire)) != set(contacts):
            continue
        back, feed = wire if strip(wire[0]) == contacts[0] else wire[::-1]
        proposed = [w for w in circuit.wires if w != wire]
        proposed.extend((normalized_wire(back, circuit.pins["-"]), normalized_wire(feed, circuit.pins["+"])))
        trial = Circuit(circuit.lesson, circuit.pins, proposed)
        if not trial.error and not trial.bare_leds:
            message = f"Both buoys share one loop. Move either end of the {a}–{b} wire."
            return PierRepair(wire, back, message, (a, b))


def extra_pier_wire(circuit):
    """If two working junctions have been joined, look for one safe wire to lift."""
    if not circuit.fault_hole or len(circuit.parts) != len(circuit.lesson.modules):
        return
    # Removing one wire can only split one net into two. Most unfinished
    # repairs need new connections, so leave their normal diagnosis alone.
    if len(set(circuit.nodes.values())) + 1 != len(circuit.lesson.networks[0]):
        return
    # A misplaced lead may precede good ones. The first reported conflict
    # need not be the junction that should be split in a different valid layout.
    if not any(all(len({circuit.nodes[p] for p in group}) == 1 for group in plan)
               for plan in circuit.lesson.networks):
        return
    for wire in reversed(circuit.wires):
        if circuit.pin_counts[circuit.net(wire[0])] < 2:
            continue
        trial = Circuit(circuit.lesson, circuit.pins, (w for w in circuit.wires if w != wire))
        if key := experiment_key(trial):
            end = circuit.fault_hole if circuit.fault_hole in wire else wire[1]
            message = circuit.error
            if circuit.bare_leds:
                message = "A has a path with no resistor. This wire lets current skip the resistors."
            return PierRepair(wire, end, message, recovered=key)


def pier_repair(number, circuit):
    """Use the same proven cut and explanation on the board and its Resume card."""
    if number == 0 and len(circuit.parts) != len(circuit.lesson.modules):
        return
    if number == 0 and not circuit.short and circuit.bare_leds and (repair := extra_pier_wire(circuit)):
        return PierRepair(repair.wire, repair.end, "This wire lets current skip the resistor.")
    if number in (0, 1) and (repair := pier_gap(circuit)):
        wire, end, action = repair
        if number == 0:
            reason = ("Current can skip the resistor." if circuit.bare_leds
                      else "The resistor has a path of its own.")
            return PierRepair(wire, end, reason)
        reason = "LED path with no resistor at A." if circuit.bare_leds else "The resistor has its own loop."
        return PierRepair(wire, end, f"{reason} {action}")
    if number == 2 and (gap := insertion_wire(circuit, first_path(number, circuit))):
        wire, part = gap
        a, b = part.pins
        message = f"Missing {part.ohms:g} Ω. Move an end to {a}. Wire {b} to its old hole."
        return PierRepair(wire, wire[0], message, insert=part)
    if (number == 2 and circuit.error and circuit.lit and not (circuit.short or circuit.bare_leds)
            and any(part.ohms and circuit.nodes[part.pins[0]] == circuit.nodes[part.pins[1]]
                    for part in circuit.parts)):
        return extra_pier_wire(circuit)
    if number == 4:
        return buoy_split(circuit)
    if number in (5, 6, 21, 22, 23, 24, 25):
        return extra_pier_wire(circuit)


def last_series_gap(circuit):
    """Name the two remaining nets only when every other junction is correct."""
    if (circuit.short or circuit.bare_leds or not circuit.error
            or len(circuit.parts) != len(circuit.lesson.modules)):
        return
    loose = circuit.open_groups(circuit.nodes)
    if loose and len(loose) == 1:
        group = loose[0]
        if len(group) == 2:
            return group
        if len(group) == 3 and group[0] in ("+", "-"):
            rail = group[0]
            free = [p for p in group[1:] if circuit.nodes[p] != circuit.nodes[rail]]
            if len({circuit.nodes[p] for p in free}) == 1:
                return free[0], rail


def draw_first_path(g):
    """Show which light is already protected or how far the loop is from 320 Ω."""
    c, route = g.c, g.first_path
    c.box((952, 510, 298, 114), DEEP, EDGE)
    led = next(m for m in route.components if m.led)
    resistor = next(m for m in route.components if m.ohms)
    if g.number == 4:
        title = "One branch working"
        other = "A2 and K2" if led.pins[0] == "A1" else "A1 and K1"
        detail = f"Give {other} a separate path."
    else:
        _, current = series_reading(led, resistor.ohms)
        title = f"{resistor.ohms:g} Ω   •   {round(current, 2):g} mA"
        detail = f"Goal 320 Ω   •   Add {320 - resistor.ohms:g} Ω in series."
    center(c, title, (1101, 528), 17, MINT if g.number == 4 else GOLD)
    draw_path(g, route, 560, 977, 1225, wide=True)
    for i, part in enumerate(route.components):
        center(c, "  ".join(part.pins), (1049 + i * 104, 584), 14, FOAM)
    center(c, detail, (1101, 606), 15, WHITE)


@cache
def miniature(part, wide, live, paths=None):
    """Reuse the mounted lamp and the resistor's color bands at native pixel edges."""
    icon = pixel_part(part, (live, 0, paths) if part.led else ())
    icon = icon.subsurface(icon.get_bounding_rect())
    if part.ohms:
        return pg.transform.scale(icon, (48, 14) if wide else (32, 12))
    return icon


def draw_path(g, diagram, y, left, right, *, wide=False, opened=frozenset(), preview=None,
              powered=True, rail_ends=(True, True)):
    """Show a charge dividing at the junction and meeting again after the branches."""
    c = g.c
    if isinstance(diagram, BuoyBanks):
        middle = (left + right) // 2
        powered = powered and diagram.lit(opened)
        draw_path(g, diagram.first, y, left, middle, wide=wide, opened=opened, preview=preview,
                  powered=powered, rail_ends=(True, False))
        draw_path(g, diagram.second, y, middle, right, wide=wide, opened=opened, preview=preview,
                  powered=powered, rail_ends=(False, True))
        return
    zoom = 3 if preview else 1
    live = diagram.conducting(opened)
    if not powered:
        live = (False,) * len(live)
    dim = "#47637c"
    split = len(diagram.lanes) == 2
    lane_size = max(map(len, diagram.lanes))
    count = len(diagram.before) + lane_size + len(diagram.after)
    inset = 20 * zoom
    cell = (right - left - 2 * inset) / count
    start = left + inset + round(cell * len(diagram.before))
    end = right - inset - round(cell * len(diagram.after))
    gap = 42 if preview else 13
    heights = (y - gap, y + gap) if split else (y,)
    phase = ((g.time - g.signal_at) / 2.2) % 1
    color = MINT if wide else FOAM
    for active, height in sorted(zip(live, heights, strict=True)):
        path = ((left, y), (start, y), (start, height), (end, height), (end, y), (right, y)) if split else (
            (left, y), (right, y))
        pg.draw.lines(c.screen, color if active else dim, False, path, 2 * zoom + 1)
        if not active:
            continue
        if c.reduced_motion:
            # On a tight fork, put the arrow on the upright leading to each branch.
            if split and not preview:
                direction = 1 if height > y else -1
                mid = y + direction * 8
                pg.draw.polygon(c.screen, GOLD, ((start - 3, mid - direction * 2),
                                                (start + 3, mid - direction * 2),
                                                (start, mid + direction * 3)))
                continue
            x = start + 22 if preview else left + 15
            r = zoom * 2 + 1
            pg.draw.polygon(c.screen, GOLD, ((x - r, height - r), (x + r, height), (x - r, height + r)))
        else:
            lengths = arc_lengths(path)
            for lag, size, ink in ((8, 3, "#e29e38"), (4, 5, GOLD), (0, 6, WHITE)):
                lag, size = lag * zoom, size * zoom
                if phase * lengths[-1] >= lag:
                    _, (x, py) = along(path, lengths, phase * lengths[-1] - lag)
                    c.box((x - size // 2, py - size // 2, size, size), ink)
    if split:
        for x in (start, end):
            c.box((x - 4, y - 4, 9, 9), INK)
            c.box((x - 3 * zoom, y - 3 * zoom, 6 * zoom + 1, 6 * zoom + 1), GOLD if any(live) else dim)
    for (x, sign, ink), show in zip(((left, "+", RED), (right, "−", "#83c5ff")), rail_ends, strict=True):
        if show:
            pg.draw.circle(c.screen, ink, (x, y), 22 if preview else 10)
            center(c, sign, (x, y - 1), 28 if preview else 16, INK)

    def icons(group, a, b, height, active):
        for i, part in enumerate(group):
            x = a + round((b - a) * (i + .5) / len(group))
            paths = diagram.side_lights(opened) if part.fixture in ("coral", "reef") else None
            image = miniature(part, wide or bool(preview), active, paths)
            if preview:
                preview.draw_part(g, part, x, height, active, opened, image)
            else:
                c.screen.blit(image, image.get_rect(center=(x, height)))

    icons(diagram.before, left + inset, start, y, any(live))
    for lane, height, active in zip(diagram.lanes, heights, live, strict=True):
        icons(lane, start, end, height, active)
    icons(diagram.after, end, right - inset, y, any(live))


def draw_branches(g):
    """Compare two circuits, or celebrate a working layout with the player's exact route."""
    c = g.c
    actual, goal = g.branch_picture
    if goal:
        for row, title, ink, y in ((actual, "Yours", RED, 537), (goal, "Goal", MINT, 596)):
            c.box((952, y - 27, 298, 55), DEEP, EDGE)
            center(c, title, (998, y - 10), 16, ink)
            center(c, row.caption(g.number), (998, y + 10), 15, WHITE)
            draw_path(g, row, y, 1052, 1232)
        return
    c.box((952, 510, 298, 114), DEEP, EDGE)
    if isinstance(actual, BuoyBanks):
        center(c, "Shared resistors", (1101, 528), 17, GOLD)
        draw_path(g, actual, 566, 977, 1225, wide=True)
        center(c, actual.caption(g.number), (1101, 606), 15, WHITE)
        return
    title, detail = {
        1: ("Loop closed", "One lamp and one 330 Ω resistor"),
        2: ("In series", "100 Ω + 220 Ω = 320 Ω"),
        4: ("Two separate paths", "One 330 Ω resistor per buoy"),
        6: ("In parallel", "680 Ω ÷ 2 = 340 Ω"),
        21: ("Both paths share 100 Ω", f"Resistors   •   {actual.caption(g.number)} total"),
    }[g.number]
    if g.number == 2:
        led = next(part for part in actual.components if part.led)
        _, current = series_reading(led, sum(part.ohms for part in actual.components))
        title += f"   •   {current:.2f} mA"
    center(c, title, (1101, 528), 17, MINT)
    draw_path(g, actual, 566, 977, 1225, wide=True)
    center(c, detail, (1101, 606), 15, WHITE)


def resistor_across_rails(circuit):
    """On the pier, the resistor can form its own loop while the lamp is still unsafe."""
    nets = circuit.nodes
    return ("A" in nets and "R1" in nets and not circuit.short and
            {nets["R1"], nets["R2"]} == {nets["+"], nets["-"]})


@dataclass(frozen=True)
class PierLinks:
    """Only show a partial series path once a player's wiring has chosen the part order."""

    pairs: tuple
    joined: tuple
    reversible: bool
    preview: int | None
    conflict: bool


def pier_links(circuit, start=None, end=None):
    """Follow real nets including spare holes. A hovered link never counts as a completed one."""
    if "A" not in circuit.nodes or "R1" not in circuit.nodes:
        return
    return series_links(circuit, circuit.lesson.networks, start, end, partial_only=True)


def pier_wire_conflict(circuit, start=None, end=None):
    """Warn while a proposed lead would rule out every remaining series path."""
    if not (start and end and {"A", "K", "R1", "R2"} <= circuit.nodes.keys()):
        return False
    links = series_links(circuit, circuit.lesson.networks, start, end)
    return bool(links and links.conflict and not all(links.joined))


def series_links(circuit, layouts, start=None, end=None, *, partial_only=False):
    """Find a compatible series layout through the lesson's parts."""
    if circuit.short:
        return
    nodes = circuit.nodes
    choices = []
    for pairs in layouts:
        nets = [{nodes[p], nodes[q]} for p, q in pairs]
        # The intended junctions have to stay on separate nets.
        if len(set.union(*nets)) != sum(map(len, nets)):
            continue
        joined = tuple(len(pair) == 1 for pair in nets)
        if partial_only and (not any(joined) or all(joined)):
            return
        choices.append((pairs, nets, joined))
    if not choices:
        return
    conflict = False
    if start and end:
        proposal = {circuit.net(start), circuit.net(end)}
        if len(proposal) == 2 and proposal.issubset(nodes.values()):
            for pairs, nets, joined in choices:
                if proposal in nets:
                    return PierLinks(pairs, joined, False, nets.index(proposal), False)
            conflict = True
    pairs, _, joined = choices[0]
    return PierLinks(pairs, joined, len(choices) > 1, None, conflict)


def draw_pier_links(g, links):
    """Use the same pier light and striped resistor as the finished path, with visible gaps."""
    lamp, resistor = g.level.modules
    draw_lamp_links(g, links, lamp, resistor, "Pier light", 510)


def draw_lamp_links(g, links, lamp, resistor, title, top, *, drops=None):
    """Share the diagram between the pier and the first two free-play components."""
    c = g.c
    c.box((952, top, 298, 114), DEEP, EDGE)
    title = "Move preview" if g.moving_wire else title
    heading = f"{title}   •   {sum(links.joined)} of 3 links"
    if drops:
        heading = f"Voltage drops   •   {sum(drops):.2f} V"
    center(c, heading, (1101, top + 16), 16, FOAM)
    y = top + 51
    spans = ((977, 1017), (1081, 1121), (1185, 1225))
    parts = (lamp, resistor) if links.pairs[0][1] == lamp.pins[0] else (resistor, lamp)
    for j, part in enumerate(parts):
        left, right = spans[j][1], spans[j + 1][0]
        x = (left + right) // 2
        pg.draw.line(c.screen, FOAM, (left, y), (right, y), 3)
        image = miniature(part, True, all(links.joined) and not g.moving_wire)
        if part.led:
            image = pg.transform.scale_by(image, 2)
        c.screen.blit(image, image.get_rect(center=(x, y)))
        if part.ohms and links.reversible and lamp.fixture:
            center(c, f"{part.ohms} Ω", (x, y + 24), 15, WHITE)
        else:
            center(c, links.pairs[j][1], (left, y + 24), 15, WHITE)
            center(c, links.pairs[j + 1][0], (right, y + 24), 15, WHITE)
    for i, (a, b) in enumerate(spans):
        ink = MINT if links.joined[i] else GOLD if links.preview == i else FOAM
        if links.joined[i]:
            pg.draw.line(c.screen, ink, (a, y), (b, y), 4)
            x = (a + b) // 2
            pg.draw.lines(c.screen, ink, False, ((x - 6, y - 11), (x - 2, y - 7), (x + 7, y - 16)), 3)
        elif links.preview == i:
            for x in range(a + 4, b - 5, 10):
                c.box((x, y - 2, 6, 4), ink)
        for x in a, b:
            pg.draw.circle(c.screen, ink, (x, y), 5, 0 if links.joined[i] else 2)
    for x, sign, ink in ((977, "+", RED), (1225, "−", "#83c5ff")):
        pg.draw.circle(c.screen, ink, (x, y), 10)
        center(c, sign, (x, y - 1), 16, INK)
    if drops:
        for x, drop in zip((1049, 1153), drops, strict=True):
            center(c, f"{drop:.3f} V", (x, top + 98), 16, SUN)
        center(c, "+", (1101, top + 98), 16, WHITE)
        return
    if links.conflict:
        note = "Try the two ends of one gap."
    elif links.preview is not None:
        note = "Dashes show the proposed link."
    elif links.reversible:
        note = "Either resistor end works."
    elif all(links.joined):
        note = "Current can flow around the loop."
    elif sum(links.joined) == 2:
        note = "One gap left to close."
    else:
        note = "Two gaps left to close."
    center(c, note, (1101, top + 98), 15, RED if links.conflict else SUN)


def pier_gap(circuit):
    """Find a removable lead that leaves a viable route through both components.

    Try the LED first. If the player also ran a resistor across both rails, make
    sure a second check can find the other lead. Never mark an unrelated jumper.
    """
    bare = circuit.bare_leds
    separate = resistor_across_rails(circuit)
    if circuit.short or not (bare or separate):
        return
    pins = ("K", "A") if bare else ("R1", "R2")
    for pin in pins:
        socket = strip(circuit.pins[pin])
        for wire in circuit.wires:
            end = next((h for h in wire if strip(h) == socket), None)
            if end is None:
                continue
            trial = Circuit(circuit.lesson, circuit.pins, (w for w in circuit.wires if w != wire))
            if trial.bare_leds or (not bare and resistor_across_rails(trial)):
                continue
            if bare and resistor_across_rails(trial):
                if not pier_gap(trial):
                    continue
                action = "Remove this wire, then check again."
            else:
                if "R1" in trial.nodes and trial.open_groups(trial.nodes) is None:
                    continue
                if bare:
                    span = "K and −" if pin == "K" else "+ and A"
                    action = f"Put 330 Ω between {span}."
                else:
                    action = "Move one end to the lamp."
            return wire, end, action


def draw_pier_bypass(g):
    """Show exactly how the lamp misses the resistor, including a separate loop."""
    c = g.c
    circuit = g.circuit
    parallel = resistor_across_rails(circuit)
    lamp, resistor = g.level.modules
    c.box((952, 510, 298, 114), DEEP, EDGE)
    title = "Resistor on a separate path" if parallel else "Lamp wired straight to power"
    center(c, title, (1101, 528), 16, RED)
    for y, part, color in ((553 if parallel else 566, lamp, RED), (581, resistor, FOAM)):
        if part.ohms and not parallel:
            continue
        icon = miniature(part, True, False)
        if not parallel:
            icon = pg.transform.scale_by(icon, 2)
        for pin, rail, sign in (("A", "+", -1), ("K", "-", 1)):
            connected = part.ohms or circuit.nodes[pin] == circuit.nodes[rail]
            x = 1101 + sign * 91
            tip = 1101 if connected else 1101 + sign * 58
            pg.draw.lines(c.screen, color, False, ((x, 566), (x, y), (tip, y)), 3)
            if not connected:
                pg.draw.line(c.screen, color, (1101 + sign * 36, y), (1101, y), 3)
        c.screen.blit(icon, icon.get_rect(center=(1101, y)))
    for x, sign, ink in ((979, "+", RED), (1223, "−", "#83c5ff")):
        pg.draw.line(c.screen, FOAM, (x, 566), (1010 if sign == "+" else 1192, 566), 3)
        pg.draw.circle(c.screen, ink, (x, 566), 11)
        center(c, sign, (x, 565), 16, INK)
    if g.wire_marker:
        detail = "The LED and resistor need one path."
    elif g.alert and g.indication:
        detail = "Keep the resistor in the lamp path."
    else:
        detail = "Check circuit to see what to fix."
    center(c, detail, (1101, 606), 15, WHITE)


EXPLORE = pg.Rect(1069, 421, 179, 35)
GAP_BUTTONS = tuple(pg.Rect(956 + j * 150, 550, 140, 37) for j in range(2))
TOGGLE = (pg.Rect(120, 650, 246, 49), pg.Rect(382, 650, 246, 49))
SINGLE = pg.Rect(120, 650, 508, 49)
THREE = tuple(pg.Rect(111 + 179 * i, 650, 172, 49) for i in range(3))
RESTORE = pg.Rect(646, 650, 212, 49)
BACK = pg.Rect(898, 650, 262, 49)


class BreakTest:
    """Try an open circuit using the mounted parts without editing or pricing a hint."""

    def __init__(self, g):
        self.resistors = tuple(m for m in g.circuit.parts if m.ohms)
        self.current, self.goal = g.branch_picture
        self.opened = set() if self.goal or isinstance(self.current, BuoyBanks) else {self.resistors[0]}

    def toggle(self, part):
        self.opened.symmetric_difference_update((part,))

    @property
    def buttons(self):
        return {1: (SINGLE,), 2: TOGGLE, 3: THREE}[len(self.resistors)]

    def key(self, g, key, index):
        """Route a keyboard comparison to the pad for that resistor."""
        if key == pg.K_r:
            g.c.press(RESTORE.center)
            self.opened.clear()
        elif index is not None and index < len(self.resistors):
            g.c.press(self.buttons[index].center)
            self.toggle(self.resistors[index])
        elif key in (pg.K_RETURN, pg.K_KP_ENTER):
            g.c.press(BACK.center)
            g.back()

    def draw_part(self, g, part, x, y, active, opened, image):
        """Keep the original color bands on a broken resistor and expose the gap."""
        c = g.c
        image = pg.transform.scale_by(image, 2 if part.ohms else 3)
        rect = image.get_rect(center=(x, y))
        c.screen.blit(image, rect)
        if part.ohms:
            box = pg.Rect(x - 66, y - 20, 132, 62)
            c.targets.append((box, partial(self.toggle, part)))
            if box.collidepoint(g.pointer):
                pg.draw.rect(c.screen, WHITE, box, 2)
            label = f"{part.pins[0]}–{part.pins[1]}   {part.ohms:g} Ω"
            ink = FOAM
            extent = drawing_motion.pose(c, (self, part, y), part in opened, .28)
            if part in opened:
                gap = 9 + round(8 * extent)
                c.box((x - gap, y - 16, gap * 2, 32), DEEP)
                arm = 4 + round(4 * extent)
                for sign in (-1, 1):
                    pg.draw.line(c.screen, RED, (x - arm, y + sign * arm), (x + arm, y - sign * arm), 5)
                label, ink = f"{part.pins[0]}–{part.pins[1]}   OPEN", RED
            elif extent:
                drawing_motion.corners(c, (x - 47, y - 12, 94, 24), MINT, round(10 * extent))
            center(c, label, (x, y + 28), 15, ink)
        else:
            label = f"{part.pins[0]}   {'ON' if active else 'OFF'}"
            center(c, label, (x, y + 39), 16, GOLD if active else FOAM)

    def explanation(self, number):
        if not self.opened:
            if self.goal:
                return "All the lights work. Open one resistor to see how the paths differ."
            return "All paths are connected. Open a resistor to test which lights depend on it."
        if isinstance(self.current, BuoyBanks) and self.current.lit(self.opened):
            return "Both buoys still light through the resistor that remains connected."
        if self.goal and len(self.opened) == 1:
            if number == 2:
                return "Your lamp still lights through the other branch. In series, either break stops the whole loop."
            if number == 4:
                return "Both your buoys go dark. With separate paths, a single break leaves one buoy lit."
            if number == 6:
                return "Your series loop breaks. In parallel, one 680 Ω path can still light the coral."
            if any(self.current.conducting(self.opened)) and not any(self.goal.conducting(self.opened)):
                return "Your shell stays lit. In the goal, opening the shared 100 Ω stops both branches."
            if not any(self.current.conducting(self.opened)) and any(self.goal.conducting(self.opened)):
                return "Your shell goes dark. In the goal, the other branch keeps it lit."
        if number == 21:
            values = {part.ohms for part in self.opened}
            if 100 in values:
                return "The shell needs the shared 100 Ω resistor on both paths. Opening it cuts power."
            if len(values) == 2:
                return "Both branches are open. The shared 100 Ω has no path back to −."
            remaining = "1 kΩ" if 470 in values else "470 Ω"
            return f"The {remaining} branch can still light the shell through the shared 100 Ω."
        if len(self.opened) == 2:
            return "Both resistors are open. There is no complete path from + to −."
        return {
            1: "Current needs a complete loop. The green light goes out when the path breaks.",
            2: "In series, both resistors carry the same current. Either break stops the whole loop.",
            4: "Each buoy needs its own path. A break in one branch should leave the other buoy lit.",
            6: "With one parallel branch open, the other still lights the coral through 680 Ω.",
        }[number]

    def draw(self, g):
        c = g.c
        c.board_buttons = True
        c.box((74, 38, 1132, 698), INK, EDGE)
        center(c, "What stays lit?", (640, 83), 26, SUN, True)
        where = "both diagrams" if self.goal else "the preview"
        note = f"Click either copy of a resistor to change {where}."
        center(c, note + " Your board and stars stay the same.", (640, 128), 18, FOAM)
        upper = ("Yours", self.current, self.opened) if self.goal else ("As built", self.current, frozenset())
        lower = ("Goal", self.goal, self.opened) if self.goal else ("Preview", self.current, self.opened)
        for y, (name, diagram, opened) in zip((243, 451), (upper, lower), strict=True):
            c.box((113, y - 91, 1054, 190), DEEP, EDGE)
            c.box((130, y - 65, 150, 130), SEA, EDGE)
            center(c, name, (205, y - 22), 16, MINT if name == "Goal" else WHITE, True)
            status = diagram.caption(g.number, opened)
            if "Ω" in status:
                center(c, "Resistance", (205, y + 5), 14, WHITE)
                center(c, status, (205, y + 30), 20, FOAM)
            else:
                center(c, status, (205, y + 22), 20, FOAM)
            draw_path(g, diagram, y, 335, 1117, opened=opened, preview=self)
        center(c, self.explanation(g.number), (640, 598), 19, WHITE)
        for i, part in enumerate(self.resistors):
            unlinked = part in self.opened
            state = "Reconnect" if unlinked else "Open"
            label = f"[{i + 1}]  {state} {part.pins[0]}–{part.pins[1]}"
            colors = (GOLD, INK) if unlinked else (TILE, WHITE)
            c.button(self.buttons[i], label, partial(self.toggle, part), *colors)
        c.button(RESTORE, "Restore all   [R]", self.opened.clear, picture="replay")
        c.button(BACK, "Back to board   [Esc]", g.back, MINT, INK, picture="back")
