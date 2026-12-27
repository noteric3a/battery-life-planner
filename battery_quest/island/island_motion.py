"""Local, interruptible feedback for physical changes to a breadboard."""

from dataclasses import dataclass

import pygame as pg

from battery_quest.common.console import GOLD, MINT, RED
from battery_quest.common.contact_motion import draw_contacts, draw_retraction
from battery_quest.island import island_board as board
from battery_quest.island.island_art import DEEP, FOAM
from battery_quest.island.probe_motion import ProbeTravel


def tidy_plug(screen, pos, age, reduced):
    """Seat a gold collar behind the real wire end, then glint once."""
    x, y = pos
    radius = 11 if reduced else 11 - round(2 * max(0, 1 - age / .22) ** 2)
    rim = pg.Rect(x - radius, y - radius, radius * 2, radius * 2)
    pg.draw.rect(screen, DEEP, rim, border_radius=5)
    pg.draw.rect(screen, GOLD, rim.inflate(-4, -4), border_radius=3)
    if not reduced and .20 <= age < .78:
        x += round(10 * (age - .20) / .58) - 5
        screen.fill("#fffadd", (x - 3, y - 9, 7, 3))
        screen.fill("#fffadd", (x - 1, y - 11, 3, 6))


@dataclass
class View:
    """Remember only the visible edits. Never alter a circuit or its undo history."""

    page: int
    pages: int
    parts: tuple
    wires: dict
    active: tuple
    selected: tuple
    tips: tuple
    bits: dict
    switch: bool
    warning: str
    moving: int | None
    pressed: int | None
    lifted_tip: int | None
    loose_end: tuple | None
    found: tuple | None

    @classmethod
    def read(cls, g):
        # A compatible replacement in Sandbox changes the part but keeps the slot.
        parts = tuple(zip(g.slots, g.level.modules, strict=True))
        warning = g.tip_warning if g.tips is not None else g.message if g.alert else ""
        loose = g.moving_end if g.moving_wire else None
        found = (h, g.indication[1]) if (h := g.marked_end) else None
        return cls(g.page, g.pages, parts, g.wires.copy(), g.start, g.selected, tuple(g.tips or ()),
                   g.bits.copy(), g.switch_open, warning, g.moving, g.switch_press, g.moving_tip, loose, found)


class EditMotion:
    """A brief mechanical snap on the part and a two-ended glint on its wire."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.previous = None
        self.frames = []
        self.paths = []
        self.retracting = []
        self.destination = None
        self.footprints = ()
        self.started = -1
        self.turn_at = -1
        self.turn_from = 0
        self.strokes = {}
        self.input_presses = {}
        self.table_presses = {}
        self.probes = ProbeTravel()
        self.probe_at = [None, None]
        self.contact_key = None
        self.contact_button = None
        self.key_at = -1
        self.preview = None
        self.preview_at = -1
        self.socket = None
        self.socket_at = -1
        self.proposal = None
        self.proposal_at = -1

    def press_contact_key(self, g, name, button):
        """Move the keyboard legend independently of the cursor and wire."""
        self.contact_key = name
        self.contact_button = button
        self.key_at = g.time

    def preview_phase(self, g, h):
        """Settle both ends of a tentative jumper together. No direction implies current."""
        route = (g.start, h) if h and g.start and h != g.start else None
        if route != self.proposal:
            self.proposal = route
            self.proposal_at = g.time
        if g.c.reduced_motion or not route:
            return 1
        return min(1, max(0, (g.time - self.proposal_at) / .22))

    def contact(self, g, h, conflict):
        """Distinguish the actual socket from other rings on its connected strip."""
        if not h or g.view.pan_button or g.view.space or g.moving is not None:
            self.socket = None
            return
        keyboard = g.c.keyboard_contact == h
        if self.socket != (h, keyboard):
            self.socket = h, keyboard
            self.socket_at = g.time
        # Finish on the diagonals, clear of adjacent contacts and their text.
        t = 1 if g.c.reduced_motion else min(1, max(0, (g.time - self.socket_at) / .145))
        d = 14 + round(4 * (1 - t) ** 2)
        reach = 5 if keyboard else 3
        ink = GOLD if keyboard or g.start else MINT
        if g.tips is not None:
            ink = RED if g.moving_tip == 0 or g.moving_tip is None and len(g.tips) != 1 else FOAM
        if conflict or g.tips is not None and g.occupied_tip(h):
            ink = RED
        x, y = board.point(h)
        # A rail can be crowded with several leads and a remote board marker.
        # Leave a bright socket at the proposed landing, below the pin labels.
        if g.moving_wire and not conflict and g.move_destination == h and h[3] in board.RAIL_PADS:
            radius = 9 + round(3 * (1 - t))
            pg.draw.circle(g.c.screen, DEEP, (x, y), radius + 1)
            pg.draw.circle(g.c.screen, GOLD, (x, y), radius, 3)
            pg.draw.rect(g.c.screen, MINT, (x - 2, y - 2, 5, 5))
        for dx in (-1, 1):
            for dy in (-1, 1):
                a, b = x + dx * d, y + dy * d
                path = ((a - dx * reach, b), (a, b), (a, b - dy * reach))
                pg.draw.lines(g.c.screen, DEEP, False, path, 4)
                pg.draw.lines(g.c.screen, ink, False, path, 2)

    def placement_corners(self, g, slot, rect, ink):
        """Snap four small brackets into place without moving the pins or hit areas."""
        if self.preview != (g.moving, slot):
            self.preview = g.moving, slot
            self.preview_at = g.time
        phase = 1 if g.c.reduced_motion else min(1, (g.time - self.preview_at) / .15)
        gap = 2 + round(7 * (1 - phase) ** 2)
        for x, dx in ((rect.left - gap, 1), (rect.right + gap - 1, -1)):
            for y, dy in ((rect.top - gap, 1), (rect.bottom + gap - 1, -1)):
                pg.draw.lines(g.c.screen, ink, False, ((x + 6 * dx, y), (x, y), (x, y + 6 * dy)), 2)

    def angle(self, g, vertical):
        """Turn only the preview. The contacts always show the actual next drop."""
        end = -90 if vertical else 0
        phase = (g.time - self.turn_at) / .17
        if g.c.reduced_motion or not 0 <= phase < 1:
            return end
        return round(end + (self.turn_from - end) * (1 - phase) ** 2)

    def turn(self, g):
        self.turn_from = self.angle(g, g.vertical_placement)
        self.turn_at = g.time

    def board_press(self):
        """A second miss deserves feedback even if the explanation is unchanged."""
        if self.previous is not None:
            self.previous.warning = ""

    def find(self, g, area):
        """Mark the revealed contact even though Find never changes the circuit."""
        if not g.c.reduced_motion:
            self.destination = g.page, g.start, g.selected, area.copy(), g.time

    def press_input(self, g, pin, *, table=False):
        """Each input springs back independently, even on another board or in a chord."""
        # The face has its own press animation. Keep console sparks off the bit.
        g.c.press_point = None
        if not g.c.reduced_motion:
            presses = self.table_presses if table else self.input_presses
            presses[pin] = g.time

    def show_input(self, g):
        """Land four amber corners on the contact, then light the relevant supply label."""
        if not g.input_message:
            return
        contact, rail = g.input_notice.contact, g.input_notice.rail
        age = g.time - g.input_notice.since
        screen = g.c.screen
        if contact and contact[1] == g.page and g.view.crop.collidepoint(board.point(contact)):
            # Draw behind the terminal names. Never paint over another pin or the cap.
            x, y = board.point(contact)
            phase = 1 if g.c.reduced_motion else min(1, age / .32)
            radius = 14 + round(9 * (1 - phase) ** 2)
            for dx in (-1, 1):
                for dy in (-1, 1):
                    a, b = x + dx * radius, y + dy * radius
                    path = ((a - dx * 7, b), (a, b), (a, b - dy * 7))
                    pg.draw.lines(screen, DEEP, False, path, 5)
                    pg.draw.lines(screen, GOLD, False, path, 3)
        if rail and rail[1] == g.page:
            rect = board.RAIL_PADS[rail[3]]
            phase = 1 if g.c.reduced_motion else max(0, min(1, (age - .20) / .26))
            if phase:
                width = round((rect.width - 4) * phase)
                screen.fill(GOLD, (rect.left + 2, rect.bottom - 3, width, 3))

    def input_age(self, g, pin, *, table=False):
        presses = self.table_presses if table else self.input_presses
        if pin in presses:
            age = g.time - presses[pin]
            if 0 <= age < .21:
                return age

    def position(self, g, pin, value):
        """Move each button or slider independently, even on a quick reversal."""
        if g.c.reduced_motion or pin not in self.strokes:
            return value
        start, origin = self.strokes[pin]
        phase = (g.time - start) / .14
        if not 0 <= phase < 1:
            return value
        return value + (origin - value) * (1 - phase) ** 2

    def fit(self, g):
        """Keep the old silhouettes for a return to the library or Undo."""
        return tuple(board.mounted_area(g, i) if board.on_page(slot, g.page) else None
                     for i, slot in enumerate(g.slots))

    def change(self, g, old, new):
        def at(h, ink, lift=False):
            if h and h[1] == g.page:
                self.frames.append((pg.Rect(board.point(h), (1, 1)).inflate(24, 24), ink, lift))

        def wire_feedback(changed, removed):
            if g.tidy_pending_paint:
                # Only the new sockets get collars. Replaying both layouts
                # would briefly draw connections that no longer exist.
                return
            if (len(changed) == len(removed) and len(changed) >= 3
                    and old.page == new.page and old.parts == new.parts):
                # Keep bulk history changes to a single frame.
                self.frames.append((g.view.crop.inflate(-30, -30), MINT, False))
                return
            if changed:
                routes = board.wire_paths(g.level.modules, g.slots, g.page, new.wires)
                for wire in changed:
                    if wire in routes:
                        self.paths.append(tuple(routes[wire]))
                        for h in wire:
                            if not old.loose_end or h != old.active:
                                at(h, GOLD if new.selected == wire else MINT)
            if removed:
                if old.parts == new.parts:
                    before = board.wire_paths(g.level.modules, g.slots, g.page, old.wires)
                    self.retracting = [path for wire, path in before.items() if wire in removed]
                for h in {h for wire in removed for h in wire}:
                    if not old.loose_end or h != old.active:
                        at(h, GOLD, True)

        self.started = g.time
        self.frames.clear()
        self.paths.clear()
        self.retracting.clear()
        if old.page != new.page or old.parts != new.parts:
            self.strokes.clear()
            self.probes.flights.clear()
        if old.page != new.page:
            self.footprints = self.fit(g)
            self.frames.append((g.view.crop.inflate(-30, -30), FOAM, False))
            if new.loose_end:
                at(new.loose_end, GOLD, True)
            elif new.found:
                at(new.found[0], GOLD)
            elif new.selected:
                for h in new.selected:
                    at(h, GOLD)
                route = board.paths(g).get(new.selected)
                if route:
                    self.paths.append(tuple(route))
            # History can change a wire and turn to the board that shows it.
            changed = {w for w, ink in new.wires.items() if old.wires.get(w, ink) != ink}
            removed = set()
            if old.parts == new.parts and old.pages == new.pages:
                changed.update(new.wires.keys() - old.wires.keys())
                removed = old.wires.keys() - new.wires.keys()
            wire_feedback(changed - {new.selected}, removed)
            return
        if old.parts != new.parts:
            current = self.fit(g)
            for rect in self.footprints:
                if rect and rect not in current:
                    self.frames.append((rect, GOLD, True))
            for part, rect in zip(new.parts, current, strict=True):
                if rect and (rect not in self.footprints or part not in old.parts):
                    self.frames.append((rect, MINT, False))
            self.footprints = current
        else:
            # The installed part stays put until a valid drop. Mark its pickup,
            # press or return without recording a circuit change.
            before = old.moving if old.moving is not None else old.pressed
            after = new.moving if new.moving is not None else new.pressed
            if before != after and old.switch == new.switch:
                index = after if after is not None else before
                if index < len(self.footprints) and (rect := self.footprints[index]):
                    self.frames.append((rect, GOLD if after is not None else FOAM, after is not None))
        if new.bits != old.bits or new.switch != old.switch:
            if new.switch != old.switch:
                # The toolbar contact is visible even when its switch is on another board.
                self.strokes[None] = g.time, self.position(g, None, old.switch)
            for i, rect in enumerate(self.footprints):
                if rect:
                    part = g.level.modules[i]
                    if part.label == "Closed switch" and new.switch != old.switch:
                        self.frames.append((board.body(g, i), FOAM, False))
                    for pin, face in board.button_faces(g, i):
                        if pin in old.bits and old.bits[pin] != new.bits[pin]:
                            self.strokes[pin] = g.time, self.position(g, pin, old.bits[pin])
                            self.frames.append((face, FOAM, False))
        if new.found and new.found != old.found:
            at(new.found[0], GOLD)
        if new.loose_end != old.loose_end:
            if new.loose_end:
                if old.loose_end == new.active and old.active == new.loose_end:
                    at(new.active, FOAM)
                at(new.loose_end, GOLD, True)
            elif new.wires == old.wires and not new.found:
                at(old.loose_end, FOAM)
        changed = {w for w, ink in new.wires.items() if old.wires.get(w) != ink}
        if new.selected and new.selected != old.selected:
            changed.add(new.selected)
        elif (old.selected and not new.selected and not new.loose_end and not g.tidy_pending_paint
              and old.selected in new.wires and old.selected not in changed):
            for h in old.selected:
                at(h, FOAM, True)
        removed = old.wires.keys() - new.wires.keys()
        wire_feedback(changed, removed)
        if old.active != new.active and not (new.loose_end or old.loose_end):
            if new.active:
                at(new.active, GOLD)
            elif not changed:
                at(old.active, FOAM, True)
        if old.tips != new.tips:
            for i in (0, 1):
                if old.tips[i:i + 1] != new.tips[i:i + 1]:
                    self.probe_at[i] = g.time
            if old.parts == new.parts:
                def positions(tips):
                    return tuple(board.point(tips[i]) if i < len(tips) and tips[i][1] == g.page else None
                                 for i in (0, 1))

                self.probes.paths(positions(old.tips), positions(new.tips), g.time)
            for h in old.tips:
                if h not in new.tips:
                    at(h, FOAM, True)
            for i, h in enumerate(new.tips):
                if i >= len(old.tips) or h != old.tips[i]:
                    at(h, DEEP if i else RED)
        elif new.lifted_tip != old.lifted_tip:
            tip = new.lifted_tip if new.lifted_tip is not None else old.lifted_tip
            if tip < len(new.tips):
                at(new.tips[tip], DEEP if tip else RED, new.lifted_tip is not None)
        if new.warning and new.warning != old.warning and board.BOARD.collidepoint(g.pointer):
            if new.moving is not None and (slot := g.drop_at(g.pointer)) is not None:
                blocker = g.occupying_part(new.moving, slot)
                rect = (self.footprints[blocker] if blocker is not None
                        else board.part_body(g.placement_part(new.moving), slot))
                self.frames.append((rect, RED, True))
            elif (i := board.part_at(g, g.pointer)) is not None:
                self.frames.append((board.body(g, i), RED, True))
            elif h := board.target_at(g, g.pointer)[0]:
                at(h, RED, True)
            else:
                self.frames.append((pg.Rect(g.pointer, (1, 1)).inflate(22, 22), RED, True))

    def prepare(self, g):
        """Sample once before drawing the live wiring. Removed paths sit underneath."""
        note = g.input_notice
        # A subsequent Help press clears the notice before taking its picture.
        # Remember whether that last painted picture had any temporary marks.
        g.tidy_visible = bool(note and note.tidy_page == g.page and note.fresh(g.time))
        if g.tidy_visible:
            for h in note.moved_plugs:
                tidy_plug(g.c.screen, board.point(h), g.time - note.since, g.c.reduced_motion)
        if g.moving is None or not board.BOARD.collidepoint(g.pointer):
            self.preview = None
        if g.c.reduced_motion:
            if self.previous is not None or self.destination:
                self.reset()
            return
        current = View.read(g)
        if self.previous is None:
            self.footprints = self.fit(g)
        elif self.previous != current:
            self.change(g, self.previous, current)
        self.previous = current
        phase = (g.time - self.started) / .20
        if 0 <= phase < 1 and self.retracting:
            screen = g.c.screen
            clip = screen.get_clip()
            screen.set_clip(clip.clip(board.BOARD))
            for path in self.retracting:
                draw_retraction(screen, path, phase)
            screen.set_clip(clip)
        else:
            self.retracting.clear()

    def draw(self, g):
        """Keep the socket, part markings and board numbers above edit feedback."""
        phase = (g.time - self.started) / .26
        editing = 0 <= phase < 1 and (self.frames or self.paths)
        if not editing and not self.destination and not self.probes.flights:
            return
        screen = g.c.screen
        clip = screen.get_clip()
        screen.set_clip(clip.clip(board.BOARD))
        if editing:
            draw_contacts(screen, phase, self.frames, self.paths)
        self.probes.draw(screen, g.time)
        if self.destination:
            page, source, wire, rect, since = self.destination
            t = (g.time - since) / .34
            if page == g.page and source == g.start and wire == g.selected and 0 <= t < 1:
                draw_contacts(screen, t, [(rect, GOLD, False)], ())
            else:
                self.destination = None
        screen.set_clip(clip)
