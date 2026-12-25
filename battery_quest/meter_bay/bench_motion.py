"""Mechanical feedback for Meter Bay. Measurements and contact geometry stay immediate."""

import pygame as pg

from battery_quest.common.console import GOLD, MINT, RED, WHITE
from battery_quest.common.contact_motion import draw_contacts
from battery_quest.island.island_art import DEEP, FOAM
from battery_quest.island.island_board import BOARD, RAIL_PADS, point
from battery_quest.meter_bay.bench_instruments import GRID, MODES, POWER_SWITCH, SCOPE_LESS, SCOPE_MORE
from battery_quest.meter_bay.bench_session import SCALES


class MeterMotion:
    """Keep independent clocks so moving a tip never interrupts a turning dial."""

    def __init__(self):
        self.last = {}
        self.times = {}
        self.clock = 0
        self.departures = {}
        self.dial_from = self.dial_to = 0
        self.scale_from = self.scale_to = 0
        self.miss = None
        self.landing = None
        self.parked = None
        self.returning = False
        self.grip = {}
        self.guide_at = 0

    def progress(self, name, duration=.24):
        return min(1, (self.clock - self.times.get(name, -1)) / duration)

    @property
    def knob(self):
        t = 1 - (1 - self.progress("mode", .20)) ** 3
        return self.dial_from + (self.dial_to - self.dial_from) * t

    @property
    def scale_position(self):
        """Restart a quick second time-base adjustment from the visible notch."""
        t = 1 - (1 - self.progress("scale", .22)) ** 2
        return self.scale_from + (self.scale_to - self.scale_from) * t

    def watch(self, c, s, *, anchor=None, cursor=None):
        self.clock = c.animation_time
        returning, self.returning = self.returning, False
        for name in ("red", "black"):
            self.grip[name] = c.menu.slide(c, ("probe", name), int(s.moving == name))
        current = dict(red=s.red, black=s.black, mode=s.mode, moving=s.moving, supply=s.powered,
                       link=s.linked, scale=s.scale, frequency=s.frequency, frozen=s.frozen,
                       reference=s.show_reference, logged=s.logged, page=s.index, anchor=anchor,
                       cursor=cursor, warning=s.message)
        previous, self.last = self.last, current
        target = tuple(MODES).index(s.mode) - 1 if s.mode in MODES else 0
        notch = SCALES.index(s.scale)
        if not previous or c.reduced_motion:
            self.times.clear()
            self.departures.clear()
            self.dial_from = self.dial_to = target
            self.scale_from = self.scale_to = notch
            self.miss = None
            return
        if s.mode != previous["mode"]:
            self.dial_from, self.dial_to = self.knob, target
        if s.scale != previous["scale"]:
            self.scale_from, self.scale_to = self.scale_position, notch
        for name, value in current.items():
            if previous[name] == value:
                continue
            if name in ("red", "black", "moving"):
                self.departures[name] = previous[name]
            self.times[name] = self.clock
        if returning and s.moving:
            self.times["moving"] = self.clock
            self.landing = None

    def guide_tip(self, c, color):
        """Show the same selected probe while the bench is behind the field guide."""
        body, shine = ("#d53b40", "#ffad92") if color == "red" else ("#172336", "#8199ba")
        phase = 1 if c.reduced_motion else min(1, (c.animation_time - self.guide_at) / .32)
        x = 492 - round(14 * (1 - phase) ** 2)
        c.box((x + 38, 117, 24, 5), "#adc4d4")
        c.box((x + 45, 117, 17, 2), WHITE)
        c.box((x + 32, 114, 12, 11), shine)
        c.box((x, 111, 35, 17), body, WHITE)
        c.box((x + 3, 114, 28, 3), shine)
        for offset in (6, 11, 16):
            c.box((x + offset, 118, 2, 8), DEEP)
        c.box((x + 30, 107, 6, 25), body, WHITE)
        c.text(f"{color.title()} selected", 568, 108, 17, MINT)

    def aim(self, c, s, hover, shared, keyboard):
        """Frame an exposed socket. Keep the original measurement until placement."""
        active = s.next_tip
        # A successful first click leaves the mouse on the red probe. Do not
        # show a collision until the player comes back or presses it again.
        if keyboard or hover != self.parked or s.message or s.black:
            self.parked = None
        if not active or not hover or self.parked or (not keyboard and hover == getattr(s, active)):
            self.landing = None
            return
        if self.landing != (active, hover):
            self.landing = active, hover
            if not c.reduced_motion:
                self.times["aim"] = self.clock
        fixed = s.black if active == "red" else s.red
        blocked = hover == fixed
        phase = 1 if c.reduced_motion else self.progress("aim", .15)
        radius = 12 + round(5 * (1 - phase) ** 2)
        x, y = point(hover)
        clip = c.screen.get_clip()
        c.screen.set_clip(clip.clip(BOARD))
        ink = RED if blocked else GOLD if keyboard else MINT if shared else "#ffd294"
        # The corners never cover the pin letter. Four diagonals mean occupied.
        for dx in (-1, 1):
            for dy in (-1, 1):
                u, v = x + dx * radius, y + dy * radius
                if blocked:
                    shape = ((u - dx * 5, v - dy * 5), (u + dx, v + dy))
                else:
                    shape = ((u - dx * 6, v), (u, v), (u, v - dy * 6))
                pg.draw.lines(c.screen, DEEP, False, shape, 5)
                pg.draw.lines(c.screen, ink, False, shape, 3)
        c.screen.set_clip(clip)

    def glint(self, c, h):
        """Briefly pick out the other holes on this physical strip in both directions."""
        if not self.landing or c.reduced_motion:
            return
        start = self.landing[1]
        col, row = h[2:]
        rail = row in RAIL_PADS
        distance = abs(col - start[2]) / 29 if rail else abs(row - start[3]) / 4
        phase = self.progress("aim", .28) - .72 * distance
        if 0 < phase < .28:
            x, y = point(h)
            width = 2 + round(6 * (1 - abs(1 - phase / .14)))
            c.box((x - width // 2, y - 10, width, 3), WHITE)

    def reject(self, c, pos):
        """Respond again even when the same occupied hole is pressed twice."""
        if not c.reduced_motion:
            self.times["miss"] = c.animation_time
            self.miss = pos

    def pose(self, pose, red):
        """Settle the grip along its own shaft without moving the metal contact."""
        dx, dy, radius, length = pose
        name = "red" if red else "black"
        phase = self.progress(name, .19)
        held = 1 - .17 * self.grip.get(name, 0)
        return dx, dy, radius, length * held * (1 - .32 * (1 - phase) ** 2)

    def board(self, c, s, link_path):
        clip = c.screen.get_clip()
        c.screen.set_clip(clip.clip(BOARD))
        for name, ink in (("red", RED), ("black", DEEP)):
            t = self.progress(name)
            old, tip = self.departures.get(name), getattr(s, name)
            if t < 1:
                marks = []
                for h, lift in ((old, True), (tip, False)):
                    if h and not (lift and h in (s.red, s.black)):
                        marks.append((pg.Rect(point(h), (1, 1)).inflate(26, 26), ink, lift))
                draw_contacts(c.screen, t, marks, ())
            if tip and self.progress("moving") < 1:
                if name == s.moving or (not s.moving and self.departures.get("moving") == name):
                    pg.draw.circle(c.screen, MINT, point(tip), 19 + round(7 * (1 - self.progress("moving"))), 2)
        if link_path and self.progress("link") < 1:
            ends = [(pg.Rect(p, (1, 1)).inflate(15, 15), GOLD, not s.linked)
                    for p in (link_path[0], link_path[-1])]
            draw_contacts(c.screen, self.progress("link"), ends, [tuple(link_path)] if s.linked else ())
        if self.miss and self.progress("miss") < 1:
            t = self.progress("miss")
            box = pg.Rect(self.miss, (1, 1)).inflate(22, 22)
            draw_contacts(c.screen, t, [(box, RED, True)], ())
        c.screen.set_clip(clip)

    def recover(self, c, rect):
        """Send two highlights toward the middle of the usable key on every refused press."""
        if c.reduced_motion:
            return
        t = min(self.progress("warning", .26), c.press_age / .24 if c.press_point else 1)
        if t < 1:
            distance = round((rect.w / 2 - 14) * (1 - t))
            for x in (rect.centerx - distance, rect.centerx + distance):
                c.box((x - 10, rect.top - 1, 20, 3), WHITE)
                c.box((x - 6, rect.bottom - 3, 12, 3), MINT)

    def scale_selector(self, c, held):
        """Six physical time-base stops. The waveform and its labels update immediately."""
        x, y = SCOPE_LESS.left + 2, SCOPE_MORE.bottom + 5
        step = (SCOPE_MORE.right - SCOPE_LESS.left) // len(SCALES)
        for i in range(len(SCALES)):
            c.box((x + step * i, y, step - 4, 4), "#0b1f31")
        left = x + round(step * self.scale_position)
        c.box((left, y, step - 4, 4), GOLD if held else MINT)
        c.box((left + 5, y, 5, 2), WHITE)

    def instrument(self, c, s):
        """Animate the hardware around a new value. Never cover or interpolate digits."""
        scope = s.mode == "Scope"
        if self.progress("mode") < 1 and not scope:
            if self.dial_from == 1 or self.dial_to == 1:
                x = 1005 if s.mode == "mA" else 1195
                pg.draw.circle(c.screen, GOLD, (x, 506), 22 + round(8 * (1 - self.progress("mode"))), 3)
        if self.progress("supply") < 1:
            width = round(POWER_SWITCH.w * (1 - self.progress("supply")))
            c.box((POWER_SWITCH.centerx - width // 2, POWER_SWITCH.bottom + 3, width, 3),
                  MINT if s.powered else GOLD)
        reading = min(self.progress(k) for k in ("red", "black", "supply", "mode", "link", "frequency", "page"))
        if scope:
            if not s.logged:
                self.scale_selector(c, s.frozen or s.moving)
            t = min(reading, *(self.progress(k) for k in ("frozen", "scale", "reference", "anchor", "cursor")))
            if t < 1:
                draw_contacts(c.screen, t, [(GRID.inflate(-10, -10), FOAM if s.frozen else MINT, False)], ())
        elif reading < 1:
            x = 975 + round(240 * reading)
            for i in range(3):
                c.box((max(975, x - 6 * i), 172, 4, 3), "#42715a" if i else "#18392f")
        if s.logged and self.progress("logged", .35) < 1:
            t = self.progress("logged", .35)
            c.box((960, 79, round(280 * (1 - (1 - t) ** 3)), 3), MINT)

    def notes(self, c, s):
        """Point out replaced notebook entries and repeatable mistakes."""
        if s.message and self.progress("warning") < 1:
            c.box((18, 681, 4, round(81 * (1 - self.progress("warning")))), GOLD)
        t = min(self.progress("page"), self.progress("logged"))
        if t < 1:
            c.box((22, 143, round(110 * (1 - (1 - t) ** 3)), 3), MINT if s.logged else WHITE)
