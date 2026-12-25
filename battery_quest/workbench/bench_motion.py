"""Physical editing feedback in battery-board coordinates, including during a zoom."""

import pygame as pg

from battery_quest.common.button_art import icon
from battery_quest.common.console import GOLD, INK, MINT, RED
from battery_quest.common.contact_motion import draw_contacts
from battery_quest.common.wiring import art_of


def ghost_lead(screen, path, color, clock):
    """March dashes along the proposed wire. Only committed wires are solid."""
    clip = screen.get_clip().inflate(6, 6)
    phase = 0 if clock is None else int(clock * 28) % 12
    for start, stop in zip(path, path[1:]):
        vector = pg.Vector2(stop) - start
        length = vector.length()
        if not length:
            continue
        if section := clip.clipline(start, stop):
            unit = vector / length
            offset = pg.Vector2(start).distance_to(section[0])
            limit = min(length, pg.Vector2(start).distance_to(section[1]) + 1)
            distance = offset - (offset - phase) % 12
            while distance < limit:
                if distance + 7 > offset:
                    a = start + unit * max(offset, distance)
                    z = start + unit * min(limit, distance + 7)
                    pg.draw.line(screen, INK, a, z, 4)
                    pg.draw.line(screen, color, a, z, 2)
                distance += 12
        phase = (phase - length) % 12


def crosshair(c, center, radius, color, changed):
    """Close pixel corners on the new contact without covering the pin itself."""
    elapsed = c.animation_time - changed
    extra = 0 if c.reduced_motion else round(8 * max(0, 1 - elapsed / .15) ** 2)
    x, y = center
    reach = max(6, radius // 3)
    for dx in (-1, 1):
        for dy in (-1, 1):
            u, v = x + dx * (radius + extra), y + dy * (radius + extra)
            corners = ((u - reach * dx, v), (u, v), (u, v - reach * dy))
            pg.draw.lines(c.screen, INK, False, corners, 5)
            pg.draw.lines(c.screen, color, False, corners, 3)


class BenchMotion:
    """Remember only visible changes. The editor owns the design, camera and history."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.previous = None
        self.frames = []
        self.paths = []
        self.started = -1
        self.rejected = None
        self.copied = ()
        self.copied_at = -1
        self.pasted = ()
        self.pasted_at = -1

    def mark_landing(self, b):
        """Mark the landing at screen scale, even on an extended breadboard."""
        if not b.app.canvas.reduced_motion:
            self.pasted = tuple(sorted(b.refs()))
            self.pasted_at = b.app.canvas.animation_time

    def land(self, c, b):
        if not self.pasted:
            return
        t = (c.animation_time - self.pasted_at) / .42
        if t >= 1 or c.reduced_motion or set(self.pasted) != b.refs():
            self.pasted = ()
            return
        # Two rising sparks frame a descending arrow, outside the contact area.
        for ref in self.pasted:
            x, top = b.camera.screen(b.rect(ref).midtop)
            y = top - 7 - round(20 * max(0, 1 - t * 1.5) ** 2)
            if y - 17 < b.viewport.top:
                continue
            for i in (-1, 1):
                dx = i * (10 + round(9 * t))
                c.box((x + dx - 2, y - 5 - int(t * 13), 5, 3), GOLD)
            if t < .8:
                for i in range(4):
                    w = 7 - 2 * i
                    c.box((x - w - 2, y - 14 + 3 * i, 2 * w + 4, 7), INK)
                for i in range(4):
                    w = 7 - 2 * i
                    c.box((x - w, y - 12 + 3 * i, 2 * w, 3), GOLD if t < .55 else MINT)

    def copy(self, b, refs):
        """A copy leaves the board unchanged, so it needs its own acknowledgement."""
        if not b.app.canvas.reduced_motion:
            self.copied = tuple(sorted(refs))
            self.copied_at = b.app.canvas.animation_time

    def copy_badges(self, screen, b):
        """Keep the symbol at screen scale and off the part's terminals."""
        age = (b.app.canvas.animation_time - self.copied_at) / .42
        if b.app.canvas.reduced_motion or age >= 1 or set(self.copied) != b.refs():
            self.copied = ()
            return
        image = icon("copy")
        boxes = []
        for ref in self.copied:
            body = b.rect(ref)
            corner = b.camera.screen(body.topleft)
            part = pg.Rect(corner, (0, 0)).union(pg.Rect(b.camera.screen(body.bottomright), (1, 1)))
            boxes.append((part, GOLD, True))
            clearance = round(10 * b.camera.frame.h / b.camera.crop.h)
            pos = (part.centerx, part.top - clearance - round(18 * (1 - (1-age)**2)))
            rect = image.get_rect(midbottom=pos)
            if not b.viewport.contains(rect.inflate(4, 4)):
                continue
            pg.draw.rect(screen, INK, rect.inflate(4, 4))
            screen.blit(image, rect)
        draw_contacts(screen, age, boxes, [])

    def observe(self, b):
        c = b.app.canvas
        if c.reduced_motion:
            if self.previous is not None or self.rejected:
                self.reset()
            return
        parts = {r: (b.rect(r), art_of(b.board[r]), b.layout.turns.get(r), r in b.refs(),
                     b.nets.power_led_on(r) and r not in b.incomplete, b.board[r].label,
                     b.board[r].profile) for r in b.layout.positions}
        wires = {w: (tuple(path), b.layout.colors.get(w)) for w, path in b.routes.items()}
        pending = b.point(b.end_hole(b.pending)) if b.pending else None
        current = parts, wires, pending, b.selected_wire, b.page, b.panels
        previous, self.previous = self.previous, current
        if not previous or (previous == current and not self.rejected):
            return
        old_parts, old_wires, start, selected, page, panels = previous
        self.started = c.animation_time
        self.frames.clear()
        self.paths.clear()

        def mark(point, color, lift=False):
            self.frames.append((pg.Rect(point, (1, 1)).inflate(14, 14), color, lift))

        if self.rejected:
            self.frames.append((self.rejected, RED, True))
            self.rejected = None
        if (page != b.page or b.panels != panels) and b.page in b.panels:
            self.frames.append((b.panels[b.page].inflate(-30, -30), MINT, False))
        for ref, part in old_parts.items():
            if ref not in parts or part[0] != parts[ref][0]:
                self.frames.append((part[0], GOLD, True))
        for ref, part in parts.items():
            if part != old_parts.get(ref):
                self.frames.append((part[0], MINT if part[3] or part[4] else GOLD, False))

        for wire, (path, color) in wires.items():
            picked = wire == b.selected_wire and selected != wire
            if picked or old_wires.get(wire) != (path, color):
                self.paths.append(path)
                for point in (path[0], path[-1]):
                    mark(point, GOLD if picked else MINT)
        for wire in old_wires.keys() - wires.keys():
            path = old_wires[wire][0]
            for point in (path[0], path[-1]):
                mark(point, GOLD, True)
        if start != pending:
            if pending:
                mark(pending, GOLD)
            elif not self.paths:
                mark(start, GOLD, True)

    def draw(self, screen, b):
        phase = (b.app.canvas.animation_time - self.started) / .26
        if 0 <= phase < 1:
            crop = b.camera.crop
            frames = [(box.move(-crop.x, -crop.y), color, lift) for box, color, lift in self.frames]
            paths = [tuple(b.camera.local(point) for point in path) for path in self.paths]
            draw_contacts(screen, phase, frames, paths)
