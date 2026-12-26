"""Keep the player's current connections in view when using a board menu."""

import pygame as pg

from battery_quest.island import island_board as board


def contacts(g, target):
    """Favor the aimed hole and held lead, then the probes and repair contacts."""
    yield target
    yield g.start
    yield g.moving_end
    yield from g.tips or ()
    yield from g.wire_marker or g.selected or ()
    if g.alert and g.indication:
        yield board.contact(g.indication[0], g.page)


def protected(workspace, g, frame):
    crop = g.view.crop
    keep = []
    for h in dict.fromkeys(contacts(g, workspace.contacts.target)):
        if not h or h[1] != g.page:
            continue
        pad = pg.Rect(board.point(h), (1, 1)).inflate(30, 30)
        if pad.colliderect(crop):
            # Leave room for the pointer's gold corners.
            keep.append(workspace.project_area(g, frame, pad.clip(crop), margin=5))
    if workspace.landing_cursor and g.moving is not None:
        point = g.view.world(workspace.landing_cursor)
        pad = pg.Rect(point, (1, 1)).inflate(48, 48)
        if pad.colliderect(crop):
            keep.append(workspace.project_area(g, frame, pad.clip(crop)))
    return keep


def position(workspace, g, frame, default, *, tray=False, instruments=False):
    """Score both edges, keeping live contacts ahead of inactive part artwork."""
    keep = protected(workspace, g, frame)
    original = default.union(default.move(4, 5))
    clear = original.collidelist(keep) == -1
    if not tray and not instruments and clear:
        return default
    mounted = []
    displays = {}
    for i, slot in enumerate(g.slots):
        if not board.on_page(slot, g.page):
            continue
        area = board.mounted_area(g, i)
        if area.colliderect(g.view.crop):
            projected = workspace.project_area(g, frame, area.clip(g.view.crop))
            mounted.append(projected)
            if instruments and g.level.modules[i].label in ("Meter", "Wave source"):
                # With a tight crop the contact can be on one edge and the
                # digits on the other. Keep the display readable first.
                case = board.body(g, i).clip(g.view.crop)
                face = workspace.project_area(g, frame, case, margin=0) if case else None
                displays[g.level.modules[i].label] = face, projected
    # Don't shift Tasks for unrelated parts when both the LCD and its source are clear.
    watch = [r for name in ("Meter", "Wave source") for r in displays.get(name, ()) if r]
    if clear and (original.collidelist(watch) if instruments else default.collidelist(mounted)) == -1:
        return default
    pads = []
    for h in g.pins.values():
        if h[1] != g.page or h[3] in board.RAIL_PADS:
            continue
        contact = pg.Rect(board.point(h), (1, 1)).inflate(24, 24)
        if contact.colliderect(g.view.crop):
            pads.append(workspace.project_area(g, frame, contact.clip(g.view.crop)))

    # Include the nearest edges of the protected areas. A small horizontal
    # nudge often frees a rail jack without moving the panel across the board.
    right = frame.right - default.w
    xs = [default.x, frame.left, right]
    for box in keep + watch:
        xs.extend((box.left - default.w - 5, box.right + 1))
    ys = (default.y, frame.bottom - default.h if default.y == frame.top else frame.top)

    def score(candidate):
        shadow = candidate.union(candidate.move(4, 5))
        hidden = [i for i, area in enumerate(keep) if shadow.colliderect(area)]
        covered = [candidate.clip(area) for area in mounted if candidate.colliderect(area)]
        distance = abs(candidate.x - default.x) + abs(candidate.y - default.y)
        clipped_pins = sum(shadow.colliderect(r) for r in pads)
        # The hole in hand comes first, followed by the meter and then the source.
        obscured = tuple(overlap.w * overlap.h for overlap in map(shadow.clip, watch))
        return (len(hidden), 0 in hidden, obscured, clipped_pins, len(covered),
                sum(r.w * r.h for r in covered), distance)

    return min((pg.Rect(x, y, *default.size) for x in xs if frame.left <= x <= right for y in ys), key=score)
