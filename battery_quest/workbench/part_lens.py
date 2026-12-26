"""A read-only close-up for lamps and resistors on a quiet campaign board."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE, font
from battery_quest.island import island_board as board
from battery_quest.island.fixture_names import fixture_name
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, center
from battery_quest.island.island_parts import icon_state, pixel_part
from battery_quest.workbench import dock_tasks


def placement(ui, g, dest):
    """Try a large card near the part. Leave a crowded circuit entirely visible."""
    keep = [pg.Rect(ui.cursor, (1, 1)).inflate(68, 68)]

    def reserve(area):
        visible = area.clip(g.view.crop)
        if visible:
            keep.append(ui.project_area(g, dest, visible))

    for i, slot in enumerate(g.slots):
        if board.on_page(slot, g.page):
            reserve(board.mounted_area(g, i))
    for rail in board.RAIL_PADS.values():
        reserve(pg.Rect(board.BOARD.left, rail.top, board.BOARD.w, rail.h))
    for badge in board.badge_areas(g):
        reserve(badge)
    for path in board.wire_paths(g.level.modules, g.slots, g.page, g.wires).values():
        for area in board.trace_areas(path):
            reserve(area)

    bounds = dest.inflate(-20, -20)
    x, y = ui.cursor
    for w, h in ((472, 148), (384, 124)):
        # For each horizontal band try the nearest free position first.
        xs = {bounds.left, bounds.right - w, x - w // 2}
        ys = {bounds.top, bounds.bottom - h}
        for area in keep:
            xs.update((area.right, area.left - w))
            ys.update((area.bottom, area.top - h))
        lefts = sorted((a for a in xs if bounds.left <= a <= bounds.right - w),
                       key=lambda a: abs(a + w // 2 - x))
        tops = sorted((b for b in ys if bounds.top <= b <= bounds.bottom - h),
                      key=lambda b: abs(b + h // 2 - y))
        for top in tops:
            band = [r for r in keep if r.bottom > top and r.top < top + h]
            for left in lefts:
                rect = pg.Rect(left, top, w, h)
                if rect.collidelist(band) < 0:
                    return rect


def ribbon(ui, g):
    """Borrow the task text on dense builds. Leave Map, Selector and the task button alone."""
    # A warning can appear here before Check, even when hovering over a different part.
    if g.circuit.short or g.circuit.bare_leds:
        return
    if ui.panels:
        return dock_tasks.CURRENT
    if ui.save_status.rect or "forecast" in ui.controls:
        return
    box = pg.Rect(124, 0, ui.controls["tasks"].left - 130, 64)
    for region in ui.regions:
        if region.window.bottom > 29 and region.window.colliderect(box):
            box.width = region.window.left - box.left - 6
    if box.w >= 460:
        return box


def lead(c, start, end, y, lit, now):
    if not lit:
        for x in range(start, end - 5, 12):
            c.box((x, y - 2, 6, 4), EDGE)
        return
    c.box((start, y - 2, end - start, 5), MINT)
    pg.draw.lines(c.screen, MINT, False, ((end - 10, y - 10), (end, y), (end - 10, y + 10)), 5)
    if not c.reduced_motion:
        x = start + int(now * 1.2 % 1 * (end - start - 10))
        c.box((x, y - 5, 10, 11), WHITE)


def heading(c, g, part, box):
    """Lay out status and signal. Leave space for the close-up below or alongside."""
    compact = box.h <= 80
    size = 28 if box.h in (80, 148) else 24
    surface = c.screen
    if part.led:
        name = fixture_name(part) or part.label
        status, color = board.lamp_reading(g, part)
    else:
        name, status, color = f"{part.ohms} Ω", "Either way", FOAM
    signal = board.lamp_signal(g, part) if part.led else None
    if box.h == 64 and g.bits:
        # The upper right still belongs to the live signal or Stored / Next.
        # Use the left for the picture and just the lower right for the label.
        picture = pg.Rect(box.left, box.top, 296, box.h)
        pg.draw.rect(surface, DEEP, picture)
        pg.draw.rect(surface, GOLD, picture.inflate(-6, -6), 3, border_radius=9)
        caption = pg.Rect(picture.right, 29, box.right - picture.right, box.h - 29)
        surface.fill(SEA, caption)
        if signal:
            badge = board.lamp_badge(signal, 1.5)
            surface.blit(badge, badge.get_rect(midleft=(caption.left + 4, caption.centery)))
            caption.left += 34
            caption.width -= 34
        text = f"{name}  ·  {status}"
        if font(22).size(text)[0] > caption.w - 8:
            text = status if part.led else name
        while size > 16 and font(size).size(text)[0] > caption.w - 8:
            size -= 1
        center(c, text, caption.center, size, color)
        return picture.left + 44, picture.right - 44, picture.centery

    pg.draw.rect(surface, DEEP, box, border_radius=12)
    pg.draw.rect(surface, GOLD, box.inflate(-6, -6), 3, border_radius=9)
    if compact:
        width = 250 if box.w >= 600 else 187
        header = pg.Rect(box.x + 7, box.y + 7, width, box.h - 14)
        pg.draw.rect(surface, SEA, header, border_top_left_radius=5, border_bottom_left_radius=5)
        if signal and width >= 250:
            badge = board.lamp_badge(signal, 2)
            surface.blit(badge, badge.get_rect(midleft=(header.left + 7, header.centery)))
            header.left += 44
            header.width -= 44
        while size > 16 and max(font(size).size(s)[0] for s in (name, status)) > header.w - 12:
            size -= 1
        center(c, name, (header.centerx, header.centery - 13), size, GOLD)
        center(c, status, (header.centerx, header.centery + 12), size, color)
        return header.right + 42, box.right - 44, box.centery

    header = pg.Rect(box.x + 7, box.y + 7, box.w - 14, size + 6)
    pg.draw.rect(surface, SEA, header, border_top_left_radius=5, border_top_right_radius=5)
    if signal:
        badge = board.lamp_badge(signal, 1.5)
        surface.blit(badge, badge.get_rect(midleft=(header.left + 4, header.centery)))
        header.left += 26
        header.width -= 26
    while size > 16 and font(size).size(name + "    " + status)[0] > header.w - 24:
        size -= 1
    title = font(size).render(name, True, WHITE)
    reading = font(size).render(status, True, color)
    surface.blit(title, title.get_rect(midleft=(header.left + 12, header.centery)))
    surface.blit(reading, reading.get_rect(midright=(header.right - 12, header.centery)))
    return box.left + 51, box.right - 51, box.centery + 5


def paint(c, g, part, box):
    """Read the mounted part each frame. A dark lamp alone never diagnoses a fault."""
    compact = box.h <= 80
    surface = c.screen
    left, right, y = heading(c, g, part, box)
    mid = (left + right) // 2
    bottom = box.bottom - 22
    art = pixel_part(part, icon_state(g, part), 4 if box.h == 148 else 3)
    if part.led:
        lit = not g.circuit.short and g.is_lit(part.pins[0])
        half = art.get_bounding_rect().w // 2 + 8
        lead(c, left + 30, mid - half, y, lit, g.now)
        lead(c, mid + half, right - 30, y, lit, g.now)
        if not compact:
            center(c, "IN", (left + 69, bottom), 23, board.LED_PLUS)
            center(c, "OUT", (right - 70, bottom), 23, board.LED_MINUS)
    else:
        c.box((left, y - 2, right - left, 5), FOAM)
        if not compact:
            center(c, "Limits current", (mid, bottom), 24, FOAM)
    surface.blit(art, art.get_rect(center=(mid, y)))
    for x, pin in zip((left, right), part.pins):
        if part.led:
            positive = x == left
            pad = board.led_pad(pin, positive, board.LED_PLUS if positive else board.LED_MINUS)
            face = pg.transform.scale_by(pad, 2)
            surface.blit(face, face.get_rect(center=(x, y)))
        else:
            pg.draw.rect(surface, FOAM, (x - 35, y - 20, 70, 42), border_radius=8)
            center(c, pin, (x, y), 25, DEEP)
        if not compact:
            center(c, board.address(g.pins[pin]).split()[-1], (x, bottom), 24, GOLD)


class PartLens:
    def __init__(self):
        self.target = self.backdrop = None
        self.suspended = False

    def suspend(self):
        """A frozen overlay can consume all mouse motion until the board returns."""
        self.target = None
        self.suspended = True

    def track(self, ui, g):
        """Start the dwell again after a tool, page, layout or camera change."""
        self.backdrop = None
        if (self.suspended or not g or not g.number or g.dock or not g.can_inspect or g.installing
                or g.drag is not None or g.wire_marker or g.view.space or g.inspected_gate is not None
                or ui.contacts.target
                or ui.drawer or ui.last_drawer or ui.strip.open or ui.extent != int(not ui.panels)
                or not ui.board_frame().collidepoint(ui.cursor) or g.view.cursor != g.c.pointer_override):
            self.target = None
            return
        i = board.part_at(g, g.pointer)
        if i is None or not (g.level.modules[i].led or g.level.modules[i].ohms) or any(board.target_at(g, g.pointer)):
            self.target = None
            return
        target = g.circuit, i, g.page, tuple(g.view.crop), ui.panels
        if self.target != target:
            self.target, self.since, self.rect = target, g.time, None
            self.placed = False

    def draw(self, ui, g, dest):
        if not self.target or g.time - self.since < .32:
            return
        if not self.placed:
            self.rect = placement(ui, g, dest)
            self.placed = True
        if box := self.rect or ribbon(ui, g):
            c = g.c
            original = c.screen.subsurface(box).copy()
            self.backdrop = original, box.topleft
            paint(c, g, g.level.modules[self.target[1]], box)
            age = g.time - self.since - .32
            if not c.reduced_motion and age < .14:
                original.set_alpha(round(255 * (1 - age / .14)))
                c.screen.blit(original, box)
                original.set_alpha(None)
            return box
