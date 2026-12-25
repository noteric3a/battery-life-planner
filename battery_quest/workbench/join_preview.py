"""Preview a proposed branch with the same leads that will be fitted on confirmation."""

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.branches import DISCRETE
from battery_quest.common.console import GOLD, INK, MINT, MUTED, RED, WHITE
from battery_quest.common.contact_motion import draw_contacts
from battery_quest.common.wiring import art_of, pins
from battery_quest.workbench.bench_motion import ghost_lead
from battery_quest.workbench.placement import reveal

SERIES = pg.Rect(245, 8, 147, 36)
PARALLEL = pg.Rect(411, 8, 159, 36)
CANCEL = pg.Rect(12, 701, 156, 37)
HOLD = pg.Rect(534, 701, 190, 37)
PREV = pg.Rect(752, 701, 118, 37)
NEXT = pg.Rect(886, 701, 118, 37)
CONNECT = pg.Rect(1032, 701, 236, 37)
ROUTE = pg.Rect(970, 0, 224, 48)


def undo_key(event):
    """Match the Undo shortcut that can close a Smart Join preview."""
    if event.type != pg.KEYDOWN or event.key != pg.K_z:
        return False
    mod = getattr(event, "mod", 0)
    return bool(mod & (pg.KMOD_CTRL | pg.KMOD_GUI)) and not mod & (pg.KMOD_ALT | pg.KMOD_SHIFT)


class JoinPreview:
    def __init__(self, edits, mode, source):
        b = edits.bench
        self.mode, self.source = mode, source
        self.crop, self.zoom = b.camera.crop.copy(), b.camera.zoom
        self.parts = [ref for ref in b.layout.positions
                      if ref != source and len(pins(art_of(b.board[ref]))) == 2]
        self.parts.sort(key=lambda r: (b.layout.positions[r][0] != b.page, b.layout.positions[r][0],
                                       b.rect(r).centery, b.rect(r).centerx, r))
        self.can_series = (art_of(b.board[source]) in DISCRETE
                           and any(art_of(edits.board[r]) in DISCRETE for r in self.parts))
        self.target = None
        self.held = False
        self.closed_by_undo = False
        self.options(edits)

    def options(self, edits):
        self.choices = [r for r in self.parts if self.mode == "parallel" or art_of(edits.board[r]) in DISCRETE]
        if self.choices:
            self.pick(edits, self.target if self.target in self.choices else self.choices[0])

    def pick(self, edits, target):
        self.target = target
        self.changed = edits.app.canvas.animation_time
        draft, self.issue = edits.plan_join(self.mode, self.source, target)
        old = edits.bench.layout.wires
        self.added = sorted(draft.wires - old) if draft else []
        self.removed = sorted(old - draft.wires) if draft else []
        self.hint(edits)

    def hint(self, edits):
        hints = []
        if len(self.choices) > 1:
            hints.append(f"{self.target} held" if self.held else "Point to preview")
            hints.append("Tab   Change part")
        if self.can_series:
            hints.append("Up / Down   Compare")
        hints.extend(("Enter   Connect", "Esc   Cancel"))
        edits.app.notice = self.issue or "     ".join(hints)

    def focus(self, edits):
        b = edits.bench
        pair = b.rect(self.source).union(b.rect(self.target))
        for wire in self.added:
            for point in b.wire_path(wire):
                pair.union_ip(pg.Rect(point, (1, 1)).inflate(12, 12))
        if not b.camera.crop.contains(pair):
            if pair.w + 24 > b.camera.crop.w or pair.h + 24 > b.camera.crop.h:
                b.camera.fit(b.area, b.area.center)
            reveal(b, pair)

    def switch(self, edits, mode):
        if mode == "series" and not self.can_series:
            edits.app.notice = "Series requires two LEDs, two resistors or one of each."
            return
        if mode == "series" and art_of(edits.board[self.target]) not in DISCRETE:
            edits.app.notice = "For series, choose an LED or a resistor with Tab first."
            edits.bench.motion.rejected = edits.bench.rect(self.target)
            return
        self.held = True
        if mode == self.mode:
            self.hint(edits)
            return
        self.mode = mode
        self.options(edits)
        self.focus(edits)

    def cycle(self, edits, step):
        if len(self.choices) == 1:
            edits.app.notice = self.issue or f"Only {self.target} fits this route. Press Enter to connect or Esc to cancel."
            return
        self.held = True
        index = (self.choices.index(self.target) + step) % len(self.choices)
        self.pick(edits, self.choices[index])
        self.focus(edits)

    def toggle_hold(self, edits, *, clicked=False):
        """Keep the chosen part while the mouse crosses other pins on its way to Connect."""
        if len(self.choices) == 1:
            return
        a = edits.app
        if clicked:
            a.dismiss_press = a.planner.pointer, a.canvas.animation_time, a.active_dialog()
        self.held = not self.held
        self.hint(edits)
        if not self.held:
            self.point(edits, a.planner.pointer)

    def cancel(self, edits):
        a, b = edits.app, edits.bench
        b.camera.crop = self.crop.copy()
        b.camera.zoom = self.zoom
        b.move_pointer(b.pointer)
        b.camera.pan_start = b.camera.pan_button = None
        edits.join_mode = None
        painted, restored = a.drawn_board, a.board_projection()
        if painted and restored and painted != restored:
            # Contacts in the visible preview still use the old camera until the board draws.
            a.board_input_covers += (painted[3], restored[3])
        a.canvas.targets.clear()
        self.pulse(edits, self.source)
        a.notice = "Preview closed. Your wiring is unchanged."

    def pulse(self, edits, ref):
        """Keep the closing spark on the board, away from the newly exposed Test button."""
        b, c = edits.bench, edits.app.canvas
        pos = b.camera.screen(b.rect(ref).center)
        c.press(pos if b.camera.frame.collidepoint(pos) else None)

    def close_key(self, edits, *, connect=False):
        a = edits.app
        if connect:
            edits.finish_join(self.target)
            if edits.join_mode:
                a.canvas.press(CONNECT.center)
                return
        else:
            self.cancel(edits)
        # A click queued behind Enter or Esc can hit Test on the first exposed frame.
        if any(r.collidepoint(a.planner.pointer) for r in (CANCEL, HOLD, PREV, NEXT, CONNECT, SERIES, PARALLEL)):
            a.dismiss_press = a.planner.pointer, a.canvas.animation_time, a.active_dialog()

    def event(self, edits, event):
        """Isolate the preview from board editing while allowing normal camera controls."""
        a, b = edits.app, edits.bench
        if event.type == pg.KEYDOWN:
            key, mod = event.key, getattr(event, "mod", 0)
            if b.camera.pan_button:
                return True
            if mod & (pg.KMOD_CTRL | pg.KMOD_GUI | pg.KMOD_ALT):
                if undo_key(event):
                    self.closed_by_undo = True
                    self.close_key(edits)
                return True
            if mod & pg.KMOD_SHIFT and key != pg.K_TAB:
                return True
            if key in (pg.K_LEFT, pg.K_RIGHT, pg.K_TAB):
                previous = key == pg.K_LEFT or mod & pg.KMOD_SHIFT
                if len(self.choices) > 1:
                    a.canvas.press((PREV if previous else NEXT).center)
                self.cycle(edits, -1 if previous else 1)
            elif not getattr(event, "repeat", False):
                if key in (pg.K_UP, pg.K_DOWN):
                    a.canvas.press((SERIES if self.mode == "parallel" else PARALLEL).center)
                    self.switch(edits, "series" if self.mode == "parallel" else "parallel")
                elif key == pg.K_h and len(self.choices) > 1:
                    a.canvas.press(HOLD.center)
                    self.toggle_hold(edits)
                elif key == pg.K_ESCAPE:
                    self.close_key(edits)
                elif key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE):
                    self.close_key(edits, connect=True)
            return True
        if event.type in (pg.WINDOWLEAVE, pg.WINDOWFOCUSLOST):
            a.planner.pointer = (-100, -100)
            return False
        if event.type not in (pg.MOUSEMOTION, pg.MOUSEBUTTONDOWN):
            return event.type == pg.DROPFILE
        a.planner.pointer = event.pos
        press = event.type == pg.MOUSEBUTTONDOWN
        if press and event.button == 3:
            self.cancel(edits)
            return True
        if b.camera.pan_button and press:
            return True
        if b.camera.pan_button or press and event.button != 1 or not b.camera.frame.collidepoint(event.pos):
            return False
        self.point(edits, event.pos, press)
        return True

    def point(self, edits, pos, press=False):
        a, b = edits.app, edits.bench
        if not b.camera.frame.collidepoint(pos):
            return
        b.move_pointer(pos)
        if self.held and not press:
            return
        end = b.hit(b.mouse)
        if end and end[0] in ("pin", "body") and end[1] in self.choices:
            if end[1] != self.target:
                self.pick(edits, end[1])
            if press:
                edits.finish_join(self.target)
        elif press:
            a.notice = self.issue or f"Click {self.target} or press Enter to connect. Esc cancels."
            b.motion.rejected = b.rect(self.target)

    def draw_leads(self, b, screen):
        c = b.app.canvas
        phase = 1 if c.reduced_motion else min(1, (c.animation_time - self.changed) / .19)
        color = RED if self.issue else MINT
        marked = []
        for ref in (self.source, *self.choices):
            rect = b.rect(ref).move(-b.camera.crop.x, -b.camera.crop.y).inflate(6, 6)
            if ref in (self.source, self.target):
                marked.append((rect, GOLD if ref == self.source else color, False))
            else:
                pg.draw.rect(screen, "#518691", rect, 1)
        draw_contacts(screen, phase, marked, [])
        for wire in self.removed:
            path = [b.camera.local(p) for p in b.wire_path(wire)]
            ghost_lead(screen, path, RED, None)
        for wire in self.added:
            path = [b.camera.local(p) for p in b.wire_path(wire)]
            ghost_lead(screen, path, color, c.motion_time)
            for pt in (path[0], path[-1]):
                pg.draw.circle(screen, INK, pt, 7, 3)
                pg.draw.circle(screen, color, pt, 7, 2)

    def draw_route(self, c):
        """Diagram the chosen topology. A short glint traces the edit, even on an unpowered board."""
        x, y = ROUTE.center
        start, end = ROUTE.left + 8, ROUTE.right - 8
        target_color = RED if self.issue else MINT
        if self.mode == "series":
            paths = [((start, y), (end, y))]
            centers = ((x - 48, y), (x + 48, y))
        else:
            paths = [((start, y), (start + 30, y), (start + 30, row),
                      (end - 30, row), (end - 30, y), (end, y)) for row in (y - 11, y + 11)]
            centers = ((x, y - 11), (x, y + 11))
        for path in paths:
            pg.draw.lines(c.screen, INK, False, path, 7)
            pg.draw.lines(c.screen, MUTED, False, path, 3)
        for u in (start, end):
            c.box((u - 5, y - 5, 11, 11), WHITE, INK)
            c.box((u - 2, y - 2, 5, 5), INK)
        phase = (c.animation_time - self.changed) / .36
        if not c.reduced_motion and 0 <= phase < 1:
            draw_contacts(c.screen, phase, [], paths)
        for center, ref, color in zip(centers, (self.source, self.target), (GOLD, target_color)):
            plate = pg.Rect(0, 0, 58, 20)
            plate.center = center
            c.box(plate, color, INK)
            label = board_buttons.caption(ref if len(ref) <= 4 else "From" if ref == self.source else "To",
                                          INK, plate.w - 4, 28, False)
            c.screen.blit(label, label.get_rect(center=center))

    def draw(self, edits):
        b, c = edits.bench, edits.app.canvas
        edits.app.drawn_join = self
        c.text("Wire preview", 16, 17, 17, WHITE, True)
        for mode, box in (("series", SERIES), ("parallel", PARALLEL)):
            c.button(box, mode.title(), lambda m=mode: self.switch(edits, m), picture=mode,
                     active=mode == self.mode, muted=mode == "series" and not self.can_series)
        explanation = ("One path through both parts" if self.mode == "series"
                       else "Two paths with shared ends")
        c.text(explanation, 584, 14, 19, WHITE)
        self.draw_route(c)
        c.text(f"From  {self.source}   {b.board[self.source].label}", 17, 53, 15, GOLD, width=520)
        c.text(f"To  {self.target}   {b.board[self.target].label}", 581, 53, 15, RED if self.issue else MINT, width=520)
        c.text(f"{self.choices.index(self.target)+1} / {len(self.choices)}", 1110, 53, 15, MUTED)
        b.draw(c)
        c.button(CANCEL, "Cancel", lambda: self.cancel(edits), picture="back")
        if self.issue:
            c.text("Check the connection below.", 187, 707, 17, RED)
        else:
            count = len(self.added)
            c.text(f"+ {count} new wire{'s' if count != 1 else ''}", 187, 707, 17, MINT)
            if self.removed:
                c.text(f"− {len(self.removed)} removed", 364, 707, 17, RED)
        if len(self.choices) > 1:
            c.button(HOLD, "Follow [H]" if self.held else "Hold part [H]",
                     lambda: self.toggle_hold(edits, clicked=True), GOLD if self.held else MINT, INK,
                     picture="mouse" if self.held else "lock")
            c.button(PREV, "Prev", lambda: self.cycle(edits, -1), picture="back")
            c.button(NEXT, "Next", lambda: self.cycle(edits, 1), picture="forward")
        ref = f" {self.target}" if len(self.target) <= 5 else ""
        label = f"Blocked{ref}" if self.issue else f"Connect{ref}"
        c.button(CONNECT, label, lambda: edits.finish_join(self.target), RED if self.issue else MINT, INK,
                 picture="warning" if self.issue else "bolt")
