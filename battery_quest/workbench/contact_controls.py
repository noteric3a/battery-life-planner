"""Reach physical sockets from the keyboard on the campaign and Logic boards."""

import pygame as pg

from battery_quest.common.wiring import hole, strip, valid_hole
from battery_quest.island import board_pages, island_board as board
from battery_quest.island.island_editor import FIND_POWER, FIND_SUPPLY
from battery_quest.island.wire_controls import wire_at_socket
from battery_quest.workbench import part_controls as parts


def stops(g):
    """Follow the visible terminals in reading order, visiting each supply rail once."""
    pins = {h for h in g.pins.values() if h[1] == g.page and h[3] not in board.RAIL_PADS}
    pins.update(hole(g.page, 1, row) for row in board.RAIL_PADS)
    return sorted(pins, key=lambda h: (h[3], h[2]))


def next_pin(g, current, reverse):
    """From a spare hole, Tab continues in the same direction as from a pin."""
    pins = stops(g)
    if reverse:
        pins.reverse()
    col, row = current[2:]
    if row in board.RAIL_PADS:
        col = 1
    position = row, col
    for h in pins:
        candidate = h[3], h[2]
        if reverse and candidate < position or not reverse and candidate > position:
            return h
    return pins[0]


def exposed(g, h):
    return h and h[1] == g.page and valid_hole(h) and board.part_at(g, board.point(h)) is None


def corresponding_socket(g, current):
    """Stay on the same strip if a component covers this hole on another board."""
    col, row = current[2:]
    target = hole(g.page, col, row)
    if exposed(g, target):
        return target
    candidates = (hole(g.page, x, y) for _, _, x, y in board.CONTACTS)
    nearest = sorted(candidates, key=lambda h: (
        strip(h) != strip(target), (h[2] - col)**2 + (h[3] - row)**2,
    ))
    return next(h for h in nearest if exposed(g, h))


def step(g, current, key, column):
    return board.step_contact(current, key, column, lambda h: exposed(g, h))


def first(g):
    """Start at the player's pointer, the repair, or a visible mounted contact."""
    pins = stops(g)
    marked = board.contact(g.indication[0], g.page) if g.indication else None
    pointed = board.probe_seat_at(g, g.pointer) or board.contact(g.pointer, g.page)
    for h in (pointed, g.moving_end, marked, g.start):
        if exposed(g, h):
            return h
    if g.view.framed is not None and g.view.framed < len(g.level.modules):
        for p in g.level.modules[g.view.framed].terminals:
            if exposed(g, h := g.pins.get(p)):
                return h
    visible = [h for h in pins if g.view.crop.collidepoint(board.point(h))]
    if visible:
        return next((h for h in visible if h[3] not in board.RAIL_PADS), visible[0])
    # An intentionally zoomed-in patch of empty holes should stay in view.
    nearby = (hole(g.page, col, row) for _, _, col, row in board.CONTACTS)
    return min((h for h in nearby if g.view.crop.collidepoint(board.point(h)) and exposed(g, h)),
               key=lambda h: pg.Vector2(board.point(h)).distance_squared_to(g.view.crop.center), default=pins[0])


def clearance(g, h):
    """Keep the nearby reading and the entire chip visible when they fit at this zoom."""
    socket = pg.Rect(board.point(h), (1, 1)).inflate(36, 36)
    if g.view.crop == board.BOARD:
        return socket
    for i, slot in enumerate(g.slots):
        if not board.on_page(slot, g.page):
            continue
        part = g.level.modules[i]
        beside_meter = part.label == "Meter" and socket.colliderect(board.body(g, i))
        if beside_meter or any(g.pins.get(name) == h for name in part.terminals):
            area = socket.union(board.mounted_area(g, i).inflate(12, 12)).clip(board.BOARD)
            if area.w <= g.view.crop.w and area.h <= g.view.crop.h:
                return area
    return socket


class ContactCursor:
    """Aim, hover and use the same game controls as a pointer. Never edit on movement."""

    def __init__(self):
        self.target = None
        self.column = None
        self.last_submit = None

    def clear(self, c):
        self.target = c.keyboard_contact = None
        self.last_submit = None

    def restore(self, g):
        """Keep the whole contact visible without recentering on every arrow."""
        if not exposed(g, self.target):
            # Undo can return an insulated component to a previously free hole.
            self.target = first(g)
            self.column = self.target[2]
        h = self.target
        area = clearance(g, h)
        crop = g.view.crop
        if not crop.contains(area):
            g.view.framed = None
            crop.x = max(area.right - crop.w, min(area.left, crop.x))
            crop.y = max(area.bottom - crop.h, min(area.top, crop.y))
            crop.clamp_ip(board.BOARD)
        g.c.keyboard_contact = h
        g.view.cursor = g.view.screen(board.point(h))
        g.pointer = g.view.pointer()

    def aim(self, app, g, h, *, vertical=False):
        if self.target != h:
            self.last_submit = None
        if not g.wire_preview_notice:
            g.input_notice = None
        g.probe_pause = None
        if not vertical:
            self.column = h[2]
        self.target = h
        self.restore(g)
        # The tutorial's trace step and live meter warnings follow a real hover.
        app.campaign.event(pg.event.Event(pg.MOUSEMOTION, pos=g.view.cursor, rel=(0, 0), buttons=(0, 0, 0)))

    def aim_part(self, app, g, choice):
        """Hand a keyboard search back to an exposed pin, never to Check circuit."""
        if g.view.framed != choice.target or (not g.start and g.tips is None):
            return
        pins = (choice.pin,) if choice.pin else g.level.modules[choice.target].terminals
        for pin in pins:
            h = g.pins[pin]
            if h != g.start and exposed(g, h) and not (g.tips and g.occupied_tip(h)):
                self.aim(app, g, h)
                return

    def find_dock_pin(self, app, g):
        """Aim only. Even with a jumper in hand, Enter or a click makes the connection."""
        if g is not app.campaign or not g.dock or g.mode != "play":
            return False
        pin = g.dock.aim_pin(g.dock.next_step())
        if not pin:
            return False
        target = g.pins[pin]
        changing_page = g.page != target[1]
        if changing_page:
            g.set_page(target[1])
        self.aim(app, g, target)
        if changing_page:
            g.drafts.save(g)
        return True

    def turn(self, app, g, box, direction=None):
        """Keep the same exposed socket and aim before the next queued Enter."""
        before = g.page
        g.c.press(box.center)
        if direction is None:
            g.set_page(g.pages)
        else:
            board_pages.step(g, direction)
        if before == g.page:
            return
        if self.target:
            self.aim(app, g, corresponding_socket(g, self.target))
        else:
            g.pointer = g.view.cursor = (-1, -1)
        if g is app.campaign:
            g.drafts.save(g)
        else:
            g.autosave()

    def tap(self, app, g, pos):
        """Use the displayed key once, even if the cursor changed before the next frame."""
        c = g.c
        if self.target:
            for direction, box in (*board_pages.STEPS.values(), (None, board_pages.ADD)):
                if box.collidepoint(pos) and any(r == box for r, _ in c.targets):
                    self.turn(app, g, box, direction)
                    return True
        key = next((k for k, box in (c.contact_buttons or {}).items() if box.collidepoint(pos)), None)
        if key is None:
            return False
        if (key == pg.K_w) != (self.target is None):
            return True
        if key == pg.K_j:
            if g.dock and g.start and g.dock.next_step().held_key == pg.K_j:
                app.workspace.find_dock_pin(app, g)
            return True
        if key == pg.K_RETURN:
            # A double click must not drop a wire or start a fresh probe pair.
            # A different contact is immediately usable, even after a keyboard step.
            if self.last_submit is not None and c.animation_time - self.last_submit < .25:
                return True
            self.last_submit = c.animation_time
        event = pg.event.Event(pg.KEYDOWN, key=key, mod=0)
        if not self.key(app, g, event) and key == pg.K_ESCAPE:
            app.campaign.event(event)
        return True

    def key(self, app, g, event):
        k, mod = event.key, getattr(event, "mod", 0)
        if g.mode != "play" or g.drag is not None or g.moving is not None or g.view.pan_button:
            return False
        if mod & (pg.KMOD_ALT | pg.KMOD_GUI | pg.KMOD_CTRL) or mod & pg.KMOD_SHIFT and k != pg.K_TAB:
            return bool(self.target and k in parts.ACCEPT)
        if k == pg.K_j and (target := g.power_aim):
            if not getattr(event, "repeat", False):
                if g.start:
                    g.c.press(FIND_SUPPLY.center)
                    g.find_supply(target)
                else:
                    g.c.press(FIND_POWER.center)
                    g.find_button_power(target)
                if exposed(g, target):
                    self.aim(app, g, target)
            return True
        if g.moving_wire and k in (pg.K_j, pg.K_x):
            if not getattr(event, "repeat", False) and not g.view.space:
                # Let the editor perform the same action as the button, including
                # a board change. Move the cursor before the next queued Enter.
                h = g.move_destination if k == pg.K_j else g.start
                if h:
                    app.campaign.event(event)
                    if exposed(g, h):
                        self.aim(app, g, h)
                    else:
                        self.clear(g.c)
            return True
        if (k in (pg.K_LEFT, pg.K_RIGHT) and not g.dock and g.tips is None
                and (g.wire_marker or g.selected)):
            if not getattr(event, "repeat", False) and not g.view.space:
                app.campaign.event(event)
                if g.moving_wire and exposed(g, g.moving_end):
                    self.aim(app, g, g.moving_end)
            return True
        if k == pg.K_w:
            if not getattr(event, "repeat", False) and not g.view.space:
                if self.target:
                    # Crossing the board preserves Aim. W on another socket
                    # explicitly moves it, including before the next draw.
                    pos = app.workspace.locate(app.workspace.cursor)
                    native = g.view.world(pos) if board.BOARD.collidepoint(pos) else (-1, -1)
                    h = board.probe_seat_at(g, native) or board.contact(native, g.page)
                    if h != self.target and exposed(g, h):
                        self.aim(app, g, h)
                    else:
                        self.clear(g.c)
                        g.pointer = g.view.cursor = (-1, -1)
                elif not g.selected and not g.wire_marker:
                    self.aim(app, g, first(g))
            return True
        if k in board_pages.STEPS:
            if not g.view.space and not getattr(event, "repeat", False):
                direction, box = board_pages.STEPS[k]
                self.turn(app, g, box, direction)
            return True
        if not self.target:
            return False
        if k == pg.K_s and g is app.campaign and g.drawn_trace_wire:
            if (not getattr(event, "repeat", False) and exposed(g, self.target)
                    and (wire := wire_at_socket(g, self.target))
                    and g.drawn_trace_wire == (self.target, wire)):
                g.select_wire(wire)
                g.drawn_trace_wire = None
                g.c.targets.clear()
                self.clear(g.c)
            return True
        if k == pg.K_ESCAPE:
            self.clear(g.c)
            g.pointer = g.view.cursor = (-1, -1)
            # Let the ordinary Esc handler restore a wire or a lifted probe.
            return not g.start and g.moving_tip is None
        if k in parts.ACCEPT:
            if not g.view.space and not getattr(event, "repeat", False) and exposed(g, self.target):
                g.motion.press_contact_key(g, "ENTER", pg.K_RETURN)
                repairing = bool(g.moving_wire)
                self.restore(g)
                parts.select_at(app, g.view.cursor)
                # A one-wire repair is finished. Give Enter back to Check and
                # let the pointer inspect lamps again, including in Guide.
                if g.selected or g.indication or self.target[1] != g.page or (repairing and not g.moving_wire):
                    self.clear(g.c)
            return True
        if k == pg.K_TAB:
            g.motion.press_contact_key(g, "TAB", k)
            self.aim(app, g, next_pin(g, self.target, mod & pg.KMOD_SHIFT))
            return True
        if k in parts.STEPS:
            g.motion.press_contact_key(g, "ARROWS", k)
            h = step(g, self.target, k, self.column)
            self.aim(app, g, h, vertical=k in (pg.K_UP, pg.K_DOWN))
            return True
        return False
