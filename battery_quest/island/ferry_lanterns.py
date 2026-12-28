"""Extend a verified Ferry bell layout without editing the campaign build."""

from dataclasses import dataclass, replace
from itertools import chain

from battery_quest.common.wiring import hole, normalized_wire, strip
from battery_quest.island import island_board as board
from battery_quest.island import wire_shape_store
from battery_quest.island.island_circuit import Circuit, bay, module_holes, pin_holes
from battery_quest.island.island_drafts import restore_slots, saved_wires, valid, valid_slots
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_levels import Lesson, led, resistance, with_gates


FERRY = 27
DOCK_LAMP = led("L1 K1", green=True, fixture="post")
DOCK_RESISTOR = resistance("U1 U2")
FERRY_BELL = ALL_LEVELS[FERRY]
BASE = replace(
    FERRY_BELL,
    title="Two ferry lanterns",
    goal="Either dock lights L1. C allows the ferry lamp L to light.",
    dialogue="Try one call with the permit off. Which lantern answers?",
    hints=("Compare the same call with C off and on.",
           "The dock lamp needs to answer either caller, even while the ferry waits."),
    modules=(*FERRY_BELL.modules, DOCK_LAMP, DOCK_RESISTOR),
    outputs=("L", "L1"),
    table=("00", "00", "01", "11", "01", "11", "01", "11"),
    requirements=("Light the dock lamp L1 for a call from A or B.",
                  "Light the ferry lamp L only for a call with permission from C."),
)


@dataclass
class FerryLanternCopy:
    lesson: Lesson
    slots: list
    wires: dict
    pages: int
    page: int
    bits: dict
    gates: tuple
    wire_shapes: dict


def ferry_lantern_lesson(gates=()):
    """Keep the normal gate picker and the original names of player-added gates."""
    return with_gates(BASE, gates)


def _spare_placements(part, page, old_parts, slots, used_strips, plug_points, fixtures):
    """Keep the copied strips, artwork and existing jumper sockets clear."""
    for slot in board.positions(part, page):
        if any(strip(h) in used_strips for h in module_holes(part, slot)):
            continue
        if board.obstruction(part, slot, old_parts, slots) is not None:
            continue
        if any(area.collidelist(fixtures) >= 0 or any(area.collidepoint(point) for point in plug_points)
               for area in board.footprint(part, bay(slot))):
            continue
        yield slot


def _place_load(original, slots, occupied, pages, current):
    """Fit the two parts together on an existing board or the editor's next blank board."""
    used = {strip(h) for h in occupied}
    for page in chain((current,), (page for page in range(pages + 1) if page != current)):
        plugs = tuple(board.point(h) for h in occupied if h[1] == page)
        old_parts = board.page_parts(original.modules, slots, page)
        fixtures = tuple(board.fixture_areas(old_parts).values())
        lamps = _spare_placements(DOCK_LAMP, page, original.modules, slots, used, plugs, fixtures)
        resistors = tuple(_spare_placements(DOCK_RESISTOR, page, original.modules, slots, used, plugs, fixtures))
        for lamp in lamps:
            _, lamp_col, lamp_row = bay(lamp)
            lamp_strips = {strip(h) for h in module_holes(DOCK_LAMP, lamp)}

            def distance(resistor):
                _, col, row = bay(resistor)
                return abs(col - lamp_col) + abs(row - lamp_row)

            for resistor in sorted(resistors, key=distance):
                if lamp_strips.intersection(map(strip, module_holes(DOCK_RESISTOR, resistor))):
                    continue
                if board.obstruction(DOCK_RESISTOR, resistor, (DOCK_LAMP,), (lamp,)) is not None:
                    continue
                lamp_part = DOCK_LAMP, bay(lamp)
                new_parts = (*old_parts, lamp_part, (DOCK_RESISTOR, bay(resistor)))
                art = board.fixture_areas(new_parts).get(lamp_part)
                if art and (art.collidelist(fixtures) >= 0 or any(art.collidepoint(point) for point in plugs)):
                    continue
                return lamp, resistor, page


def _ground_socket(circuit, source, occupied, modules, slots):
    """Find a free socket on a strip genuinely fed with 0 V in the original."""
    ground = circuit.nodes["-"]
    strips = {strip(h) for h in occupied if circuit.net(h) == ground}
    page, col = source[1:3]
    choices = []
    for board_page in {end[1] for end in occupied}:
        parts = board.page_parts(modules, slots, board_page)
        covers = (*[case for case, *_ in board.installed(parts).values()], *board.fixture_areas(parts).values())
        choices.extend(
            h for point, column, row in board.dots()
            if (h := hole(board_page, column, row)) not in occupied and strip(h) in strips
            and not any(area.collidepoint(point) for area in covers)
        )
    return min(choices, key=lambda h: (h[1] != page, h[3] >= 0, abs(h[1] - page), abs(h[2] - col), h),
               default=None)


def copy_ferry_lanterns(record):
    """Prepare a protected new lamp in a copy of an electrically complete Ferry bell."""
    if not valid(FERRY, record):
        return None
    gates = tuple(record.get("gates", ()))
    original = with_gates(FERRY_BELL, gates)
    pages, current = record["pages"], record["page"]
    if not valid_slots(original, record["slots"], pages):
        return None  # Replay saves needing a placement migration before using them as a source.
    slots = restore_slots(record["slots"])
    wires = saved_wires(record)
    wire_shapes = wire_shape_store.decode(record.get("wire_shapes"), wires, pages, board.BOARD)
    pins = pin_holes(original, slots)
    circuit = Circuit(original, pins, wires)
    if circuit.error or circuit.bare_leds or any(not row.passed for row in circuit.rows):
        return None

    occupied = set(pins.values()) | {h for wire in wires for h in wire}
    placement = _place_load(original, slots, occupied, pages, current)
    if placement is None:
        return None
    lamp, resistor, page = placement
    first_gate = len(FERRY_BELL.modules)
    slots[first_gate:first_gate] = [lamp, resistor]
    lesson = ferry_lantern_lesson(gates)
    pins = pin_holes(lesson, slots)
    wires[normalized_wire(pins["K1"], pins["U1"])] = "Auto"
    if ground := _ground_socket(circuit, pins["U2"], occupied | set(pins.values()), lesson.modules, slots):
        wires[normalized_wire(pins["U2"], ground)] = "Auto"
    return FerryLanternCopy(lesson, slots, wires, max(pages, page + 1), page, record["bits"].copy(), gates, wire_shapes)
