"""One physical plan for a catalog swap or a custom load with different pins."""

from copy import deepcopy

import pygame as pg

from battery_quest.common.console import BG, GOLD, INK, MINT, MUTED, PANEL, RED, WHITE
from battery_quest.common.contact_motion import draw_contacts
from battery_quest.common.wiring import ROWS, art_of, pins
from battery_quest.workbench import workbench_ui as ui
from battery_quest.workbench.bench_motion import ghost_lead
from battery_quest.workbench.bench_view import BenchView


def attached_wires(b, ref):
    """Include leads on the occupied hole itself, leaving adjacent strip holes alone."""
    pads = {h for end, h in b.pad_holes.items() if end[1] == ref}
    return sorted(wire for wire in b.layout.wires
                  if any(end[:2] == ("pin", ref) or end in pads for end in wire))


class PartChange:
    def __init__(self, edits, ref):
        self.ref = ref
        self.name = self.spot = self.draft = self.after = None
        self.removed = attached_wires(edits.bench, ref)
        self.changed = edits.app.canvas.animation_time

    def plan(self, edits, name, profile):
        """Use the validated draft values, including any edits made after picking a preset."""
        self.name = name
        self.draft = deepcopy(edits.board)
        part = self.draft[self.ref]
        part.label, part.profile = name, profile
        self.spot = edits.app.footprint_position(self.ref, art_of(part))
        layout = self.draft.wiring
        layout.remove_wires(self.removed)
        layout.turns.pop(self.ref, None)
        layout.positions[self.ref] = self.spot

    def view(self, b, board):
        """An independent camera keeps both the live circuit and the draft untouched."""
        trial = BenchView(b.app, draft=board)
        trial.camera = deepcopy(b.camera)
        page = trial.layout.positions[self.ref][0]
        if page != b.page or trial.panels != b.panels:
            trial.page_to(page)
        else:
            trial.page = page
        trial.select([self.ref])
        trial.change_preview = self
        return trial

    def prepare_views(self, b):
        """Frame the affected leads once so toggling does not move the board."""
        self.before = self.view(b, b.board)
        self.proposed = self.view(b, self.draft)
        area = self.before.selection_bounds()
        for wire in self.removed:
            for point in self.before.wire_path(wire):
                area.union_ip(pg.Rect(point, (1, 1)).inflate(18, 18))
        if self.before.page == self.proposed.page:
            area.union_ip(self.proposed.selection_bounds())
            self.before.reveal_area(area)
            self.proposed.camera = deepcopy(self.before.camera)
        else:
            self.before.reveal_area(area)
            self.proposed.reveal_selection()

    def flip_view(self, c):
        self.after = None if self.after else self.proposed
        self.changed = c.animation_time

    def draw_view(self, edits, frame):
        self.header(edits)
        b = self.after or self.before
        b.camera.frame = frame
        b.draw(edits.app.canvas, show_tooltip=False)

    def install(self, edits):
        """Install exactly the reviewed wiring. Undo also restores the previous framing."""
        b = edits.bench
        b.cancel()
        edits.checkpoint(track_view=True)
        edits.board.wiring = self.draft.wiring
        edits.board[self.ref] = self.draft[self.ref]
        b.refresh()
        if self.spot[0] != b.page:
            b.page_to(self.spot[0])
        b.select([self.ref])
        b.reveal_selection()
        b.motion.mark_landing(b)
        edits.app.pin_ref = None
        edits.app.notice = f"Replaced {self.ref} with {self.name}. Check its pins. Ctrl+Z restores the original wiring."

    def header(self, edits):
        c, b = edits.app.canvas, edits.bench
        c.screen.fill(BG)
        c.box((0, 0, 1280, 72), PANEL)
        self.compare(edits, (self.name, self.draft[self.ref].profile), 12)
        x = round(c.menu.slide(c, "installed part", 533 if self.after else 29))
        c.box((x, 68, 410, 3), MINT if self.after else GOLD)
        page, col, row = self.spot
        moved = self.spot != b.layout.positions[self.ref]
        c.text("Moves to" if moved else "Stays at", 1008, 12, 14, GOLD if moved else MINT, True)
        c.text(f"Board {page + 1}   ·   {ROWS[row]}{col + 1}", 1008, 36, 17, WHITE)

    def draw_leads(self, b, screen):
        c = b.app.canvas
        phase = 1 if c.reduced_motion else min(1, (c.animation_time - self.changed) / .22)
        body = b.rect(self.ref).move(-b.camera.crop.x, -b.camera.crop.y).inflate(7, 7)
        draw_contacts(screen, phase, [(body, MINT if self.after else GOLD, False)], [])
        if self.after:
            return
        for wire in self.removed:
            path = [b.camera.local(p) for p in b.routes[wire]]
            ghost_lead(screen, path, RED, c.motion_time)
            for point in (path[0], path[-1]):
                pg.draw.circle(screen, INK, point, 8, 3)
                pg.draw.circle(screen, RED, point, 8, 2)

    def warning_text(self):
        n = len(self.removed)
        if not n:
            return "No wires will be removed."
        count = "1 wire" if n == 1 else f"{n} wires"
        return f"{count} removed in preview" if self.after else f"Swap will disconnect {count}."

    def warning(self, c, x, y):
        if self.removed:
            for i in range(3):
                c.box((x + i * 11, y + 8, 7, 3), RED)
        c.text(self.warning_text(), x + (38 if self.removed else 0), y, 16, WHITE if self.removed else MINT)

    def compare(self, edits, hover, y, empty=False):
        c = edits.app.canvas
        old = edits.board[self.ref]
        new_label = hover[0] if hover else "Try a different search" if empty else "Choose a card"
        for x, label, name, profile, art, ink in (
            (29, f"Now   {self.ref}", old.label, old.profile, art_of(old), GOLD),
            (532, "New part", new_label, hover[1] if hover else None,
             hover[1].art if hover else "", MINT),
        ):
            if art or profile:
                ui.draw_part_icon(c, profile, pg.Rect(x, y + 3, 64, 47), art_hint=art)
            c.text(label, x + 81, y, 14, ink, True, width=240)
            if art or profile:
                c.text(f"{len(pins(art))} pins", x + 344, y, 14, MUTED)
            c.text(name, x + 81, y + 24, 17, WHITE, width=360)
        step = 3 if c.reduced_motion or not hover else int((c.animation_time - self.changed) * 12) % 7
        for i in range(3):
            for row in range(5):
                x = 459 + 15 * i + 3 * (2 - abs(2 - row))
                c.box((x, y + 15 + 4 * row, 6, 4), WHITE if step == i else MINT)
