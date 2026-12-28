"""Persist optional jumper waypoints independently of electrical connections."""

from battery_quest.common.wiring import normalized_wire, valid_hole


MAX_WAYPOINTS = 12


def _local_page(wire, page, pages):
    return type(page) is int and 0 <= page < pages and any(end[1] == page for end in wire)


def prune(shapes, wires, pages):
    """Keep bends only while their exact jumper and local board still exist."""
    return {(wire, page): points for (wire, page), points in shapes.items()
            if wire in wires and _local_page(wire, page, pages)}


def encode(shapes):
    """Write separate optional records so an invalid bend cannot discard a jumper."""
    return [[list(a), list(b), page, [list(point) for point in points]]
            for ((a, b), page), points in shapes.items()]


def decode(records, wires, pages, bounds):
    """Recover valid, ordered board-space points from the optional save field."""
    shapes = {}
    if not isinstance(records, list):
        return shapes
    for record in records:
        if not isinstance(record, list) or len(record) != 4:
            continue
        a, b, page, points = record
        if not all(isinstance(h, list) and valid_hole(h) and h[1] < pages for h in (a, b)):
            continue
        wire = normalized_wire(tuple(a), tuple(b))
        if wire not in wires or not _local_page(wire, page, pages):
            continue
        if not isinstance(points, list) or not 1 <= len(points) <= MAX_WAYPOINTS:
            continue
        if not all(isinstance(p, list) and len(p) == 2 and all(type(v) is int for v in p)
                   and bounds.collidepoint(p) for p in points):
            continue
        shapes[wire, page] = tuple(tuple(p) for p in points)
    return shapes
