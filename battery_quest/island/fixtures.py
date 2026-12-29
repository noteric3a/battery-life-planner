"""Objective sprites on a 27 × 18 grid between the two wire contacts.

Save IDs, rather than translated titles or the ordering on the map, select art.
A fixture changes the housing and display name. The LED profile, polarity and pin names
continue to drive the circuit, scoring, inventory and autosave.
"""

from dataclasses import replace
from functools import cache

import pygame as pg

from battery_quest.island.fixture_names import NAMES as NAMES, fixture_name as fixture_name

HOUSINGS = {
    0: "lantern", 1: "pier", 2: "sail", 3: "bridge", 4: "port starboard",
    6: "coral", 7: "moon", 8: "padlock", 9: "extractor_driver", 10: "message_receiver",
    11: "fog", 12: "storm", 13: "crate stack", 14: "signpost", 15: "beacon",
    16: "pump_driver", 17: "antenna", 18: "heart", 19: "buoy", 20: "west east",
    21: "reef", 26: "berry", 27: "bell", 28: "ticket", 29: "mooring dock",
    30: "hydrophone", 31: "boat repeater", 32: "berth", 33: "lock", 34: "flags",
    35: "red_tower green_tower", 36: "downlink uplink", 37: "vote",
    38: "sign", 39: "curtain", 40: "camera", 41: "drum", 42: "tuner",
    43: "quaver pair", 44: "inspection_tag recheck_gate", 45: "pack_one pack_two",
    46: "comet", 47: "sunrise", 48: "sos", 49: "orbiter satellite",
    50: "rocket shuttle",
}

def dress(index, lesson):
    lamps = iter(HOUSINGS.get(index, "").split())
    modules = tuple(replace(m, fixture=next(lamps)) if m.led else m for m in lesson.modules)
    if next(lamps, None):
        raise ValueError(f"Unexpected extra lamp for stop {index}")
    return replace(lesson, modules=modules)


INK, NAVY, GREY, WHITE = "#13162b", "#2c3b5b", "#7895b1", "#fff2d6"
GOLD, TAN, WOOD, PINK = "#ffbd43", "#f89343", "#8a4440", "#ff709e"
BLUE, CYAN, ICE, LEAF = "#1f70af", "#49cfdf", "#adffff", "#2baf67"

CLOCK_ART = {
    "camera", "heart", "drum", "buoy", "tuner", "quaver", "pair",
    "inspection_tag", "recheck_gate", "pack_one", "pack_two", "east", "west",
    "sos", "orbiter", "satellite", "rocket", "shuttle",
}
PIER_ART = {"lantern", "pier", "sail", "bridge", "port", "starboard", "reef", "coral"}
FLASH_ART = {
    "berry", "moon", "padlock", "bell", "ticket", "mooring", "dock", "post", "hydrophone",
    "comet", "sunrise", "boat", "repeater", "lifeboat", "message_receiver", "fog", "berth", "lock", "flags", "storm",
    "red_tower", "green_tower", "crate", "stack", "uplink", "downlink", "vote", "signpost",
    "beacon", "sign", "pump_driver", "extractor_driver", "curtain", "antenna",
}
FIXTURE_SPRITE = (14, 0, 27, 18)
SIGNAL_ART = {"pump_driver", "extractor_driver", "curtain", "camera", "inspection_tag", "recheck_gate",
              "message_receiver"}


@cache
def harbor_icon(n, pin, high):
    """Draw what a switch represents, independently of whether L received a signal."""
    s = pg.Surface((18, 12), pg.SRCALPHA)
    if n == 11:
        label = "Clear" if high else "Fog"
        if high:
            for dx, dy in ((0, 5), (5, 0), (4, 4), (4, -4)):
                for sign in (-1, 1):
                    s.fill(GOLD, (8 + sign * dx, 5 + sign * dy, 2, 2))
            pg.draw.circle(s, GOLD, (9, 6), 4)
            pg.draw.circle(s, WHITE, (9, 6), 3)
        else:
            for x, y in ((5, 5), (9, 3), (13, 5)):
                pg.draw.circle(s, GREY, (x, y), 3)
            s.fill(WHITE, (1, 6, 13, 2))
            s.fill(ICE, (4, 9, 13, 2))
    elif n == 32:
        label = "Boat" if high else "Free"
        s.fill(BLUE, (0, 10, 18, 2))
        s.fill(ICE, (1, 10, 6, 1))
        for x in (0, 16):
            s.fill(TAN, (x, 5, 2, 6))
            s.fill(WHITE, (x, 5, 2, 2))
        if high:
            pg.draw.polygon(s, GOLD, [(2, 7), (15, 7), (12, 10), (5, 10)])
            s.fill(WHITE, (8, 0, 1, 7))
            pg.draw.polygon(s, WHITE, [(7, 0), (7, 5), (3, 5)])
            pg.draw.polygon(s, PINK, [(10, 1), (10, 5), (14, 5)])
        else:
            s.fill(CYAN, (5, 7, 5, 1))
            s.fill(ICE, (11, 9, 3, 1))
    elif pin == "A":
        label = "Ask" if high else "Idle"
        s.fill(WHITE, (3, 0, 2, 11))
        s.fill(GREY, (1, 10, 7, 2))
        if high:
            pg.draw.polygon(s, GOLD, [(5, 0), (16, 3), (5, 7)])
            s.fill(WHITE, (6, 1, 3, 3))
        else:
            pg.draw.polygon(s, GREY, [(5, 4), (11, 7), (5, 10)])
    else:
        label = "High" if high else "Low"
        y = 2 if high else 8
        s.fill(BLUE, (0, y, 18, 12 - y))
        s.fill(CYAN, (0, y, 18, 2))
        s.fill(ICE, (2, y - 1, 5, 2))
        s.fill(WHITE, (11, 0, 3, 12))
        for h in range(1, 12, 4):
            s.fill(PINK, (11, h, 5, 2))
    return pg.transform.scale_by(s, 2), label


@cache
def input_icon(flags, raised):
    """Separate a caller's flare or a raised pennant from the answer lamp."""
    s = pg.Surface((17, 15), pg.SRCALPHA)
    if flags:
        s.fill(WHITE if raised else GREY, (3, 1, 1, 13))
        s.fill(GREY, (1, 13, 6, 2))
        s.fill(ICE, (2, 13, 3, 1))
        if raised:
            pg.draw.polygon(s, TAN, [(4, 1), (15, 4), (4, 8)])
            s.fill(WHITE, (4, 2, 4, 2))
            s.fill(GOLD, (8, 3, 4, 2))
        else:
            pg.draw.polygon(s, GREY, [(4, 7), (9, 10), (4, 12)])
    else:
        s.fill(WHITE if raised else GREY, (7, 4, 1, 6))
        s.fill(WHITE if raised else GREY, (5, 8, 6, 2))
        pg.draw.polygon(s, TAN if raised else GREY, [(1, 10), (15, 10), (12, 13), (4, 13)])
        s.fill(CYAN if raised else BLUE, (0, 13, 16, 1))
        s.fill(ICE, (3, 13, 5, 1))
        if raised:
            s.fill(GOLD, (5, 2, 5, 4))
            s.fill(WHITE, (6, 2, 3, 3))
            for x, y in ((1, 4), (12, 4), (3, 0), (10, 0)):
                s.fill(GOLD, (x, y, 2, 2))
    return pg.transform.scale_by(s, 2)


@cache
def watch_icon(n, pin, bit):
    """Keep the two reports visually separate from the third switch."""
    if n == 28 and pin != "C":
        # Each rider raises a hand to request a ticket.
        s = pg.Surface((17, 15), pg.SRCALPHA)
        coat = (PINK if pin == "A" else CYAN) if bit else GREY
        s.fill(coat, (3, 9, 9, 6))
        s.fill(TAN, (4, 3, 7, 6))
        s.fill(INK, (8, 5, 2, 2))
        s.fill(coat, (4, 1, 7, 3))
        s.fill(WHITE, (5, 3, 8, 1))
        if bit:
            s.fill(coat, (12, 5, 2, 6))
            s.fill(GOLD, (12, 2, 3, 4))
            s.fill(WHITE, (14, 1, 1, 2))
        return pg.transform.scale_by(s, 2), "Rider" if bit else "Idle"
    if n == 30 and pin != "C":
        s = pg.Surface((17, 15), pg.SRCALPHA)
        for tip in ((3, 7), (13, 7), (8, 2), (8, 12)):
            pg.draw.line(s, GOLD if bit else GREY, (8, 7), tip, 3)
        if bit:
            for x, y in ((2, 10), (5, 1), (14, 4), (11, 13)):
                s.fill(ICE, (x, y, 2, 2))
        pg.draw.circle(s, NAVY, (8, 7), 3)
        pg.draw.circle(s, WHITE, (8, 7), 2)
        return pg.transform.scale_by(s, 2), "Run" if bit else "Still"
    if n == 30 and pin == "C":
        s = pg.Surface((17, 15), pg.SRCALPHA)
        pg.draw.circle(s, GREY, (8, 7), 7)
        pg.draw.circle(s, NAVY, (8, 7), 6)
        pg.draw.circle(s, PINK if bit else GREY, (8, 7), 4)
        if bit:
            s.fill(WHITE, (7, 5, 2, 2))
        return pg.transform.scale_by(s, 2), "Record" if bit else "Off"
    if n in (27, 28) and pin == "C":
        s = pg.Surface((17, 15), pg.SRCALPHA)
        s.fill(GOLD if bit else GREY, (1, 1, 15, 13))
        s.fill(WHITE if bit else NAVY, (3, 3, 11, 9))
        if bit:
            pg.draw.lines(s, LEAF, False, [(4, 7), (7, 10), (12, 4)], 2)
        else:
            s.fill(GREY, (5, 7, 7, 2))
        return pg.transform.scale_by(s, 2), ("Permit" if n == 27 else "Crew") if bit else "Off"
    if pin != "C":
        label = ("Down", "Up") if n == 34 else ("Idle", "Call")
        return input_icon(n == 34, bit), label[bit]
    if n == 12 and not bit:
        return harbor_icon(11, pin, 1)
    s = pg.Surface((17, 15), pg.SRCALPHA)
    if n == 12:
        for x, y in ((4, 6), (8, 4), (12, 6)):
            pg.draw.circle(s, GREY, (x, y), 3)
        s.fill(WHITE, (3, 6, 11, 2))
        pg.draw.polygon(s, GOLD, [(8, 6), (12, 6), (9, 10), (12, 10), (6, 15), (8, 11), (5, 11)])
        for x in (2, 13):
            s.fill(CYAN, (x, 10, 1, 3))
        label = "Storm"
    elif bit:
        pg.draw.polygon(s, WHITE, [(0, 7), (5, 2), (11, 2), (16, 7), (11, 12), (5, 12)])
        pg.draw.circle(s, BLUE, (8, 7), 5)
        pg.draw.circle(s, INK, (8, 7), 3)
        s.fill(ICE, (6, 4, 2, 3))
        s.fill(WHITE, (10, 8, 2, 2))
        label = "Watch"
    else:
        pg.draw.lines(s, GREY, False, [(1, 6), (5, 9), (11, 9), (15, 6)], 2)
        for x in (3, 8, 13):
            s.fill(GREY, (x, 9, 2, 3))
        label = "Away"
    return pg.transform.scale_by(s, 2), label


@cache
def voter(pin, yes, *, tip=None):
    """Each bird raises its wing for its own vote, including a lone C."""
    s = pg.Surface((18, 16), pg.SRCALPHA)
    ink, trim = {"A": (TAN, GOLD), "B": (BLUE, CYAN), "C": (LEAF, "#86f493")}[pin]
    lift = int(bool(yes))
    # Feet, jacket and white bib.
    for x in (4, 10):
        s.fill(TAN, (x, 14, 3, 2))
    s.fill(INK, (3, 7 - lift, 11, 8))
    s.fill(ink, (4, 8 - lift, 9, 6 + lift))
    s.fill(WHITE, (6, 9 - lift, 5, 4 + lift))
    # Distinct crests make the three silhouettes readable even without colour.
    s.fill(INK, (3, 4 - lift, 10, 7))
    s.fill(INK, (4, 3 - lift, 8, 2))
    s.fill(trim, (4, 5 - lift, 8, 5))
    s.fill(trim, (5, 4 - lift, 6, 2))
    for x in {"A": (5,), "B": (5, 9), "C": (4, 7, 10)}[pin]:
        s.fill(ink, (x, 2 - lift, 2, 3))
    for x in (6, 10):
        s.fill(INK, (x, 6 - lift, 1, 2))
    s.fill(INK, (7, 8 - lift, 4, 2))
    s.fill(GOLD, (7, 8 - lift, 4, 1))
    s.fill(trim, (2, 10 - lift, 3, 3))
    if tip is None:
        tip = 2 if yes else 13
    pg.draw.line(s, INK, (13, 10), (16, tip), 4)
    pg.draw.line(s, trim, (13, 10), (16, tip), 2)
    if tip == 2:
        s.fill(WHITE, (15, 1, 2, 2))
    return s


def capture_frame(age):
    """Use the same short reaction on the practice screen and the mounted lamps."""
    return 1 + int(age / .12) if age is not None and 0 <= age < .72 else 0


def flash_state(lamp, row):
    """A lit signpost can change its arrow while the lamp stays on."""
    direction = row.levels.get("C") if lamp.fixture == "signpost" and row else None
    return lamp.pins[0], direction


def refresh_fixture_flashes(g, *, restoring=False):
    """Keep each lit fixture on its own visual clock."""
    if g.circuit.error:
        g.fixture_flash_at.clear()
        return
    row = g.live
    reading = row or g.circuit
    active = (
        flash_state(lamp, row) for lamp in g.circuit.parts if lamp.fixture in FLASH_ART
        and lamp.pins[0] in reading.lit and lamp.pins[0] not in reading.unprotected
    )
    start = -1 if restoring else g.time
    prior = {} if restoring else g.fixture_flash_at
    g.fixture_flash_at = {state: prior.get(state, start) for state in active}


def clock_frame(g, lamp):
    """Live lamps react to the input. Clocked lamps wait for their stored bit to rise."""
    if lamp.fixture in PIER_ART:
        pin = lamp.pins[0]
        start = g.pier_lit_at.get(pin)
        if start is None or g.c.reduced_motion:
            return 0
        if g.mode == "flow" and pin in g.flow.leds:
            # A trace can reach the two buoys at different times.
            return capture_frame((g.flow_phase - g.flow.leds[pin]) * g.flow_duration / g.flow.stages)
        return capture_frame(g.time - start) if g.mode == "play" else 0
    if lamp.fixture not in CLOCK_ART and lamp.fixture not in FLASH_ART:
        return 0
    if g.c.reduced_motion or g.mode != "play" or g.circuit.short or lamp not in g.circuit.parts:
        return 0
    if lamp.fixture in FLASH_ART:
        started = g.fixture_flash_at.get(flash_state(lamp, g.live))
        return capture_frame(g.time - started) if started is not None else 0
    if g.tick_at is None:
        return 0
    frame = capture_frame(g.time - g.tick_at)
    if not frame:
        return 0
    source = g.circuit.signal_source(g.circuit.led_source(lamp.pins))
    if source not in ("Q0", "Q1") or not g.bits[source] or g.tick_from & (1 << int(source[1])):
        return 0
    return frame


def draw_fixture(surface, name, lit, green, frame=0, route=None, *, mounted=True, unknown=False):
    """Use wide silhouettes at the base, away from the anode and cathode."""
    s = surface.subsurface(FIXTURE_SPRITE)
    if mounted:
        s.fill(GREY, (0, 8, 27, 3))
        s.fill(WHITE, (0, 8, 27, 1))
    deep, paint, edge, glow = (
        ("#105947", "#21b86c", "#66ed9b", "#88ff86") if green
        else ("#922a46", "#ec4740", "#ff9570", "#ffbb45")
    )
    glass = glow if lit else NAVY
    light = "#fffec2" if lit else "#55607d"

    def r(x, y, w, h, col):
        s.fill(col, (x, y, w, h))

    def panel(x, y, w, h, col):
        r(x, y, w, h, INK)
        r(x + 1, y + 1, w - 2, h - 2, col)

    def dot(x, y, radius, col):
        pg.draw.circle(s, col, (x, y), radius)

    def poly(col, *pts):
        pg.draw.polygon(s, col, pts)

    def line(col, *pts, width=1):
        pg.draw.lines(s, col, False, pts, width)

    def lamp(x=13, y=7, radius=4):
        dot(x, y, radius, INK)
        dot(x, y, radius - 1, glass)
        dot(x, y, radius - 2, light)
        r(x - 1, y - 2, 2, 1, WHITE if lit else edge)

    def water():
        for x in (1, 9, 17):
            r(x, 16, 8, 2, BLUE)
            r(x + 2, 15, 5, 2, CYAN)
            r(x + 3, 15, 3, 1, ICE)

    def tower(x, y):
        panel(x - 4, y, 9, 7, glass)
        r(x - 2, y + 1, 4, 4, light)
        r(x - 6, y + 6, 13, 2, INK)
        poly(INK, (x - 6, y), (x, y - 4), (x + 6, y))
        r(x - 3, y - 1, 7, 1, paint)

    def crate(x, y):
        # The empty bays and loaded crates match the counting lesson.
        panel(x, y, 10, 9, NAVY)
        if not lit:
            for i in range(6):
                r(x + 2 + i, y + 1 + i, 1, 1, GREY)
                r(x + 7 - i, y + 1 + i, 1, 1, GREY)
            return
        r(x + 1, y + 1, 8, 7, GOLD)
        r(x + 1, y + 1, 8, 1, light)
        r(x + 1, y + 2, 1, 6, TAN)
        r(x + 8, y + 2, 1, 6, TAN)
        for i in range(6):
            r(x + 2 + i, y + 2 + i, 1, 1, WOOD)
            r(x + 7 - i, y + 2 + i, 1, 1, WOOD)
        r(x + 1, y + 7, 8, 1, glow)

    def flag(x, y, color):
        r(x, y, 2, 15 - y, INK)
        if lit:
            poly(INK, (x + 1, y), (x + 12, y + 3), (x + 1, y + 8))
            poly(color, (x + 2, y + 1), (x + 10, y + 3), (x + 2, y + 6))
            r(x + 2, y + 2, 4, 3, light)
            r(x, y + 1, 1, 10, GOLD)
            r(x + 6, y + 3, 4, 1, glow)
            r(x + 1, y + 1, 1, 10, light)
        else:
            poly(INK, (x + 1, y + 2), (x + 7, y + 7), (x + 1, y + 10))
            poly(deep, (x + 2, y + 4), (x + 5, y + 7), (x + 2, y + 8))
            r(x, y, 2, 2, GREY)
        r(x - 2, 14, 7, 3, INK)
        r(x - 1, 14, 5, 1, GREY)

    if name == "buoy":
        # A striped spar buoy with a rotating lens and two flotation collars.
        poly(INK, (5, 14), (10, 6), (16, 6), (21, 14))
        for y, w, col in ((8, 3, paint), (10, 4, WHITE), (12, 5, paint)):
            r(13 - w, y, 2 * w + 1, 2, col)
            r(12 - w, y, 1, 2, deep)
        panel(3, 12, 21, 5, deep)
        r(5, 13, 16, 1, edge)
        r(10, 13, 6, 2, WHITE)
        panel(9, 1, 9, 7, glass)
        r(11, 0, 5, 1, INK)
        r((11, 10, 11, 12, 14, 13, 12)[frame], 2, 3, 4, light)
        r(7, 7, 13, 1, INK)
        if frame:
            # The bright edge crosses the glass before the beam reaches the other side.
            left = frame <= 3
            x, tip = (9, 0) if left else (17, 26)
            y = (4, 5, 4, 2, 2, 4, 5)[frame]
            poly(glow, (x, 3), (tip, y - 2), (tip, y + 2), (x, 5))
            line(WHITE, (x, 4), (tip, y))
        elif lit:
            for x in (3, 18):
                r(x, 4, 6, 1, GOLD)
                r(x + 2, 3, 2, 3, light)
        water()
    elif name in ("port", "starboard", "mooring"):
        poly(INK, (4, 12), (8, 8), (18, 8), (22, 12), (20, 16), (6, 16))
        r(6, 11, 15, 4, deep)
        r(8, 9, 11, 4, paint)
        r(7, 12, 13, 2, WHITE)
        r(8, 10, 11, 1, edge)
        panel(9, 2, 9, 8, glass)
        r(11, 3, 4, 5, light)
        r(8, 8, 11, 2, INK)
        if name == "starboard":
            poly(INK, (7, 3), (13, 0), (19, 3))
            r(11, 2, 5, 1, paint)
        else:
            panel(8, 0, 11, 4, paint)
        if name == "mooring":
            # The loose eye bobs on the end of its rope.
            x, y = ((22, 7), (21, 10), (22, 8), (22, 5), (21, 4), (21, 6), (22, 9))[frame]
            line(INK, (14, 12), (19, 12), (x, y), width=3)
            line(GOLD, (14, 12), (19, 12), (x, y))
            dot(x, y, 4, INK)
            dot(x, y, 3, GOLD)
            dot(x, y, 2, WOOD)
        if lit:
            for x in (4, 18):
                r(x, 5, 5, 1, light)
            r(8, 10, 11, 1, light)
        water()
        if lit:
            r(9, 16, 9, 1, glow)
            r(11, 17, 5, 1, light)
            if name in ("port", "starboard"):
                # A flat red cap points out to port, a cone sends its beam to starboard.
                side = -1 if name == "port" else 1
                x = 13 + 5 * side
                reach = (6, 2, 4, 6, 8, 8, 7)[frame]
                y = (5, 6, 5, 4, 3, 4, 5)[frame]
                tip = x + side * reach
                poly(glow, (x, 5), (tip, y - 2), (tip, y + 2), (x, 6))
                line(light, (x, 6), (tip, y))
                if frame:
                    for sign in (-1, 1):
                        r(12 + sign * (5 + frame), 15 + (frame % 2), 3, 1, ICE)
    elif name == "hydrophone":
        # A cabled underwater microphone and a recorder screen share one housing.
        water()
        panel(1, 1, 20, 13, "#4d6985")
        panel(3, 3, 16, 8, ICE if lit else NAVY)
        if lit:
            line(NAVY, (5, 7), (8, 7), (10, 5), (12, 8), (14, 6), (16, 7))
            r(5 + 2 * frame, 4, 2, 1, light)
        else:
            r(8, 6, 6, 1, GREY)
        r(5, 11, 4, 1, GOLD if lit else GREY)
        line(INK, (20, 6), (24, 6), (24, 12), (22, 13), width=2)
        poly(INK, (19, 13), (24, 12), (26, 14), (24, 17), (19, 17))
        r(20, 14, 4, 2, CYAN if lit else GREY)
    elif name == "post":
        # A broad lantern head and tall cast post still read at the compact size.
        if lit:
            sweep = (14, 7, 9, 11, 14, 16, 18)[frame]
            shore = min(22, 2 * sweep - 12)
            poly(glow, (sweep, 9), (sweep + 2, 9), (shore + 3, 14), (shore, 14))
            line(light, (sweep + 1, 9), (shore + 1, 14))
            r(shore, 14, 4, 1, ICE)
        panel(10, 10, 7, 7, "#496079")
        r(11, 11, 2, 5, "#90a8b6")
        r(15, 11, 1, 5, NAVY)
        panel(4, 15, 19, 3, "#4d6680")
        r(6, 16, 15, 1, GREY)
        panel(4, 4, 19, 8, "#34506e")
        r(5, 10, 17, 1, "#9c7652")
        panel(6, 5, 15, 5, glass)
        if lit:
            r(7, 6, 13, 3, glow)
            r(sweep, 6, 3, 3, light)
            r(sweep, 6, 2, 1, WHITE)
        else:
            r(8, 6, 4, 2, "#617a96")
            r(15, 6, 4, 2, "#617a96")
        r(13, 6, 1, 3, NAVY)
        poly(INK, (2, 4), (6, 2), (10, 0), (16, 0), (21, 2), (24, 4), (22, 5), (4, 5))
        line("#8fa3b0", (6, 3), (11, 1), (16, 1), (21, 3))
        r(11, 2, 5, 1, "#b98858")
    elif name == "dock":
        # The protected signal drives the dock's hinged loading ramp.
        water()
        panel(1, 9, 9, 8, WOOD)
        r(2, 9, 7, 2, GREY)
        poly(INK, (15, 11), (26, 11), (24, 15), (18, 16))
        r(16, 10, 10, 2, ICE)
        r(19, 13, 5, 1, CYAN)
        tip = (24, 9) if lit else (13, 2)
        line(INK, (8, 9), tip, width=5)
        line(GOLD, (8, 8), (tip[0], tip[1] - 1), width=2)
        if lit:
            r(10, 8, 14, 3, light)
        dot(8, 9, 3, INK)
        dot(8, 9, 2, TAN)
        r(3, 12, 4, 2, light)
        if lit and frame:
            r(9 + 2 * frame, 7, 3, 1, glow)
    elif name in ("lantern", "pier", "repeater"):
        if name == "lantern":
            line(INK, (9, 5), (9, 2), (11, 0), (15, 0), (17, 2), (17, 5), width=2)
            panel(6, 5, 15, 11, deep)
            panel(8, 5, 11, 10, glass)
            r(10, 7, 2, 6, light)
            r(13, 9, 3, 4, light)
            panel(5, 3, 17, 4, paint)
            r(8, 4, 5, 1, edge)
            panel(4, 14, 19, 4, paint)
            r(8, 15, 11, 1, GOLD)
            r(6, 17, 15, 1, INK)
            if lit:
                # Light the wick, then let the flame settle inside the glass.
                r(9, 7, 9, 7, "#ff9230")
                x = (13, 12, 13, 14, 13, 12, 14)[frame]
                y = (7, 11, 9, 8, 6, 7, 7)[frame]
                poly(light, (x, y), (16, 12), (13, 13), (10, 12))
                r(12, 11, 3, 2, WHITE)
                if frame:
                    for sign in (-1, 1):
                        r(12 + sign * (7 + frame // 2), 13 - frame, 2, 1, glow)
        else:
            panel(11, 5, 5, 12, WOOD)
            r(12, 9, 1, 7, TAN)
            panel(5, 14, 17, 4, GREY)
            if name == "pier":
                panel(1, 12, 25, 4, TAN)
                for x in (4, 20):
                    r(x, 10, 3, 8, INK)
                    r(x, 11, 3, 1, WHITE)
            tower(13, 4)
            if name == "pier" and lit:
                # The green beacon sweeps the dock and lights the two end posts.
                y = (8, 3, 5, 7, 9, 11, 10)[frame]
                for x, side in ((5, -1), (21, 1)):
                    tip = x + 3 * side
                    poly(glow, (13 + 4 * side, 6), (tip, y - 2), (tip, y + 1))
                    line(light, (13 + 4 * side, 6), (tip, y))
                    if frame == 0 or frame >= 4:
                        r(x - 1, 10, 3, 2, glow)
                        r(x, 10, 1, 2, WHITE)
                r(7, 12, 13, 1, glow)
            if name == "repeater":
                for x, d in ((5, -2), (21, 2)):
                    line(CYAN if lit else NAVY, (x, 2), (x + d, 4), (x + d, 7), (x, 9))
                    if lit:
                        r(x, 4, 2, 4, light)
                if lit:
                    # The dock sends one acknowledgement out from the beacon.
                    radius = 11 if not frame else 5 + frame
                    for direction in (-1, 1):
                        x = 13 + direction * radius
                        line(glow, (x, 3), (x + direction, 5), (x + direction, 7), (x, 9))
                    r(8, 15, 11, 1, glow)
    elif name in ("west", "east"):
        # Distinguish the two headlands even before the beams switch on.
        west = name == "west"
        x = 1 if west else 18
        panel(x, 11, 8, 6, WHITE)
        poly(INK, (x - 1, 12), (x + 3, 9), (x + 8, 12))
        r(x + 3, 13, 2, 2, glass)
        poly(INK, (7, 17), (10, 6), (16, 6), (19, 17))
        poly(WHITE, (9, 16), (11, 6), (15, 6), (17, 16))
        r(10, 12, 7, 2, paint)
        r(12, 15, 3, 2, WOOD)
        r(1 if west else 6, 16, 20, 2, NAVY)
        tower(13, 4)
        if lit:
            x = 0 if west else 26
            y = (5, 1, 2, 4, 6, 7, 6)[frame]
            poly(glow, (13, 6), (x, max(0, y - 2)), (x, y + 3))
            line(light, (13, 5), (x, y), width=2)
    elif name in ("red_tower", "green_tower"):
        for x in (9, 15):
            panel(x, 8, 3, 8, GREY)
        line(INK, (10, 10), (16, 14))
        line(INK, (10, 14), (16, 10))
        panel(5, 13, 17, 4, paint)
        panel(6, 2, 15, 9, deep)
        r(8, 4, 11, 5, paint)
        r(9, 5, 9, 3, glass)
        # The two rotating lenses sweep in opposite directions.
        sweep = (0, 0, 1, 2, 3, 5, 6)[frame]
        if name == "red_tower":
            sweep = 6 - sweep
        r(9 + sweep, 5, 3, 3, light)
        if name == "red_tower":
            panel(5, 0, 17, 4, paint)
        else:
            poly(INK, (4, 3), (13, 0), (22, 3))
            r(10, 2, 7, 1, edge)
        if lit:
            r(8, 14, 11, 1, light)
            for x in (2, 21):
                r(x, 5, 4, 2, glow)
            if frame:
                left = sweep < 3
                edge_x, lens = (0, 5) if left else (26, 21)
                y = 2 + frame
                poly(glow, (lens, 5), (edge_x, y - 2), (edge_x, y + 2), (lens, 7))
                line(light, (lens, 6), (edge_x, y))
        water()
    elif name == "beacon":
        if lit:
            # A rotating lens casts its beam over the cap, clear of the contacts.
            x = (13, 0, 4, 9, 17, 22, 26)[frame]
            if frame:
                poly(glow, (13, 7), (max(0, x - 3), 1), (min(26, x + 3), 1))
                line(light, (13, 7), (x, 0))
            else:
                for left in (2, 20):
                    r(left, 5, 4, 1, glow)
                    r(left + 1, 4, 2, 3, light)
        dot(13, 8, 8, INK)
        dot(13, 8, 7, deep)
        dot(13, 8, 6, paint)
        lamp(13, 8, 5)
        if lit and frame:
            r(9 + frame, 6, 2, 4, WHITE)
        panel(3, 12, 21, 5, GREY)
        for x in (5, 8, 17, 20):
            r(x, 14, 2, 1, INK)
        r(11, 13, 5, 3, glass)
        r(6, 17, 15, 1, INK)
    elif name == "lifeboat":
        # Rescue cutter with a wheelhouse, signal lamp and a life ring.
        poly(INK, (1, 10), (17, 10), (25, 7), (21, 16), (5, 16))
        poly(TAN, (3, 11), (17, 11), (23, 9), (20, 14), (6, 14))
        r(6, 12, 10, 1, WHITE)
        panel(5, 5, 13, 6, WHITE)
        for x in (7, 12):
            r(x, 6, 4, 3, glass)
        r(4, 4, 15, 2, INK)
        panel(8, 0, 7, 5, paint)
        r(10, 1, 3, 3, light)
        dot(16, 12, 4, deep)
        dot(16, 12, 3, WHITE)
        dot(16, 12, 2, paint)
        water()
        if lit:
            # The rescue beacon sweeps the water before settling on the horizon.
            y = (3, 6, 5, 3, 1, 2, 3)[frame]
            line(GOLD, (15, 2), (24, y))
            r(22, y - 1, 4, 3, light)
            if frame:
                r(6 - frame, 14, 4, 1, WHITE)
                r(12 + frame * 2, 16, 3, 1, ICE)
    elif name in ("sail", "boat", "berth"):
        if name != "berth":
            poly(INK, (1, 10), (25, 10), (20, 16), (6, 16))
            r(5, 11, 16, 3, paint)
            r(8, 12, 10, 1, WHITE)
            if name == "sail":
                r(12, 0, 2, 11, INK)
                # Raise both sails without covering the deck lamp.
                top = (1, 7, 6, 4, 2, 0, 1)[frame] if lit else 4
                width = (8, 3, 4, 6, 7, 9, 9)[frame] if lit else 6
                poly(WHITE if lit else GREY, (11, top), (11, 9), (12 - width, 9))
                poly(paint if lit else deep, (14, top), (14, 9), (14 + width, 9))
                if lit:
                    r(14, 0, 5 + (frame % 3), 2, light)
                    r(15, 6, max(1, width - 5), 1, WHITE)
                r(6, 12, 13, 1, glow if lit else NAVY)
                lamp(13, 8, 3)
            else:
                panel(7, 4, 13, 7, WHITE)
                r(6, 3, 15, 2, deep)
                for x in (9, 14):
                    r(x, 6, 4, 3, glass)
                r(13, 1, 4, 2, light)
                if lit:
                    # Sweep light across the two cabin windows as the signal arrives.
                    shine = (16, 9, 10, 11, 14, 15, 16)[frame]
                    r(shine, 6, 2, 3, light)
                    r(12, 0, 6, 2, glow)
        else:
            for x in (2, 20):
                panel(x, 4, 5, 12, TAN)
                r(x, 7, 5, 2, WHITE)
            # Lower the mooring chain beneath the free-berth marker.
            sag = (15, 9, 10, 11, 13, 14, 15)[frame] if lit else 9
            line(INK, (5, 6), (13, sag), (21, 6), width=3)
            line(GREY, (5, 6), (13, sag), (21, 6))
            lamp(13, 5, 5)
            if lit:
                r(12, 8, 2, 4, GOLD)
                poly(light, (10, 10), (16, 10), (13, 13))
            else:
                r(9, 5, 8, 2, GREY)
        water()
        if name == "sail" and lit:
            x = 3 + 3 * (frame or 3)
            r(x, 16, 5, 1, glow)
            r(x + 2, 17, 3, 1, ICE)
        if name == "berth" and lit:
            r(10, 15, 7, 1, glow)
            r(12, 17, 3, 1, light)
        if name == "boat" and lit:
            width = 2 + (frame or 6)
            r(13 - width, 16, 2 * width, 1, glow)
            r(10, 17, 6, 1, light)
    elif name in ("bridge", "lock"):
        for x in (3, 18):
            panel(x, 3, 6, 13, GREY)
            r(x, 5, 6, 2, WHITE)
        if name == "bridge":
            line(INK, (1, 11), (6, 3), (13, 9), (21, 3), (25, 11))
            # Each half pivots from its own end of the gap.
            dx, dy = ((7, 0), (2, 6), (3, 6), (4, 5), (5, 4), (6, 3), (7, 1))[frame] if lit else (2, 6)
            for x, side in ((1, 1), (25, -1)):
                axle = x + 5 * side
                tip = axle + dx * side, 12 - dy
                line(INK, (x, 12), (axle, 12), tip, width=4)
                line(TAN if lit else WOOD, (x, 12), (axle, 12), tip, width=2)
                if lit:
                    line(light, (axle, 11), (tip[0], tip[1] - 1))
                dot(axle, 12, 2, INK)
                r(axle - 1, 11, 2, 2, glow if lit else GREY)
        else:
            # Both lock doors retract into the side walls, exposing the channel.
            gap = (5, 0, 1, 2, 3, 4, 5)[frame] if lit else 0
            r(8, 7, 11, 9, BLUE)
            r(9, 9, 9, 2, CYAN)
            r(11, 12 + frame % 3, 4, 1, ICE)
            for x in (7 - gap, 13 + gap):
                panel(x, 7, 7, 9, WOOD)
                r(x + 2, 8, 1, 7, TAN)
                r(x + 4, 8, 1, 7, TAN)
                r(x + 1, 10, 5, 1, GOLD if lit else GREY)
        lamp(13, 5)
        water()
    elif name in ("reef", "coral"):
        # The center is the shared LED. Each gold edge marks one conducting path.
        sides = route if lit and route is not None else (lit, lit)
        if name == "reef":
            for x, y in ((5, 8), (9, 5), (13, 4), (17, 5), (21, 8)):
                dot(x, y, 4, INK)
                dot(x, y, 3, PINK)
                line("#914a91", (x, y - 1), (13, 14), width=2)
            poly(INK, (1, 9), (25, 9), (18, 17), (8, 17))
            poly("#914a91", (3, 10), (23, 10), (17, 15), (9, 15))
            for x in (5, 10, 16, 21):
                y = 14 if x in (5, 21) else 15
                dot(x, y, 3, INK)
                dot(x, y, 2, CYAN)
            lamp(13, 9, 6)
        else:
            for x, y in ((5, 6), (13, 1), (21, 6)):
                line(INK, (13, 16), (x, 11), (x, y), width=4)
                line(PINK, (13, 16), (x, 11), (x, y), width=2)
                r(x - 3, y + 3, 7, 2, paint)
                dot(x, y + 1, 2, light)
            panel(5, 14, 17, 4, BLUE)
            lamp(13, 9)
        for j, x in enumerate((5, 21)):
            active = j < len(sides) and sides[j]
            y = 9 if name == "reef" else 6
            dot(x, y, 4, INK)
            dot(x, y, 3, glow if active else NAVY)
            if active:
                dot(x, y, 2, light)
                if frame:
                    bx = 2 + frame % 2 if not j else 24 - frame % 2
                    by = 7 - frame + j
                    dot(bx, by, 2, BLUE)
                    dot(bx, by, 1, ICE)
            else:
                r(x - 2, y - 1, 4, 2, GREY)
    elif name == "message_receiver":
        # A radio case with an antenna and a protected acceptance indicator.
        line(INK, (6, 6), (3, 1), width=3)
        line(GREY, (6, 6), (3, 1))
        panel(2, 5, 23, 12, NAVY)
        r(4, 8, 12, 6, INK)
        for i in range(3):
            r(5 + 4*i, 10, 2, 2, GREY)
        r(17, 8, 7, 7, INK)
        r(18, 9, 5, 5, light)
        if lit and frame:
            r(22, 2 + frame % 2, 3, 1, ICE)
    elif name == "flags":
        # A single match signal, separate from the two independently raised input flags.
        for sign, color in ((-1, paint), (1, GOLD)):
            x = 13 + sign * 7
            y = (1, 6, 4, 2, 1, 2, 1)[frame] if lit else 5
            line(INK, (13, 15), (x, 1), width=3)
            line(light if lit else GREY, (13, 15), (x, 1))
            poly(INK, (x, y - 1), (x + sign * 6, y + 2), (x, y + 7))
            poly(color if lit else deep, (x, y), (x + sign * 5, y + 2), (x, y + 5))
            r(x, y + 1, 1, 3, light)
        panel(7, 6, 13, 11, NAVY if not lit else deep)
        for y in (9, 12):
            r(9, y, 9, 2, light)
        if lit:
            r(11, 2, 5, 1, GOLD)
            r(13, 0, 1, 5, WHITE)
    elif name == "berry":
        for x in (10, 16):
            dot(x, 8, 7, INK)
            dot(x, 8, 6, paint if lit else NAVY)
        poly(deep if lit else NAVY, (6, 11), (20, 11), (13, 17))
        for x in (8, 13, 18):
            poly(LEAF, (13, 5), (x - 2, 0), (x + 3, 1))
            r(x, 7, 2, 2, light)
        r(11, 11, 2, 2, light)
        r(16, 11, 2, 2, light)
        if lit:
            r(6, 6, 2, 4, edge)
            r(8, 5, 4, 1, light)
            r(12, 14, 3, 1, glow)
            # A single glint crosses the seeds when the first button is held.
            if frame:
                x, y = ((7, 6), (10, 8), (11, 11), (15, 10), (18, 7), (20, 5))[frame - 1]
                r(x - 2, y, 5, 1, GOLD)
                r(x, y - 2, 1, 5, WHITE)
                r(x - 1, y - 1, 2, 2, light)
    elif name == "storm":
        # L grants a launch. Lightning would imply that C (the storm) is high.
        x = (5, 1, 1, 2, 3, 4, 5)[frame] if lit else 1
        poly(INK, (x, 9), (x + 12, 9), (x + 20, 6), (x + 16, 14), (x + 3, 14))
        poly(paint if lit else NAVY, (x + 2, 10), (x + 13, 10), (x + 18, 8),
             (x + 15, 13), (x + 4, 13))
        r(x + 4, 11, 11, 1, light)
        panel(x + 4, 4, 10, 6, glass)
        r(x + 5, 5, 4, 3, light)
        r(x + 2, 3, 12, 2, INK)
        r(x + 6, 1, 3, 2, light)
        water()
        if lit:
            for dx, y in ((0, 8), (2, 11), (0, 13)):
                r(dx, y, x, 2, CYAN)
                r(dx + 1, y, max(1, x - 2), 1, WHITE)
            r(20, 4, 6, 1, GOLD)
            r(21, 3, 3, 2, light)
    elif name in ("fog", "moon", "sunrise"):
        if name == "moon":
            dot(13, 9, 8, INK)
            dot(13, 9, 7, light)
            dot(16, 6, 6, NAVY)
            # The star settles inside the crescent only when L is high.
            if lit:
                x = (17, 24, 23, 21, 19, 17, 16)[frame]
                y = (5, 2, 2, 3, 4, 5, 6)[frame]
                size = 3 if frame == 5 else 2
                r(x, y - size, 1, 2 * size + 1, GOLD)
                r(x - size, y, 2 * size + 1, 1, GOLD)
                r(x, y, 1, 1, WHITE)
                if 1 < frame < 5:
                    r(x + 2, y - 1, 2, 1, WHITE)
                r(7, 10, 1, 2, GOLD)
                r(9, 13, 3, 1, GOLD)
            else:
                r(16, 4, 2, 2, GREY)
        elif name == "sunrise":
            # The disk rises once when the input goes high. Water masks its bottom edge.
            y = (10, 14, 13, 12, 10, 9, 10)[frame] if lit else 14
            if lit:
                for side in (-1, 1):
                    line(GOLD, (13 + side * 6, y - 5), (13 + side * 9, y - 8), width=2)
                    r(12 + side * 10, y - 1, 3, 2, GOLD)
                r(12, y - 10, 3, 2, GOLD)
            dot(13, y, 8, INK)
            dot(13, y, 7, glass)
            dot(13, y, 5, light)
            r(2, 12, 23, 3, BLUE)
            water()
            if lit:
                r(9, 12, 9, 1, GOLD)
                r(10 + frame % 3, 14, 5, 1, WHITE)
                r(12, 16, 3, 1, GOLD)
        else:
            # A revolving warning light above two staggered banks of fog.
            for x, y in ((4, 12), (8, 10), (19, 10), (23, 12)):
                dot(x, y, 4, INK)
                dot(x, y, 3, GREY)
            panel(7, 8, 13, 5, deep)
            panel(9, 1, 9, 9, glass)
            r(11, 0, 5, 1, INK)
            r(11, 2, 2, 5, light)
            if lit:
                for side in (-1, 1):
                    length = 3 + ((frame if side == 1 else 6 - frame) % 7) if frame else 6
                    tip = 13 + side * (4 + length)
                    line(glow, (13 + side * 5, 5), (tip, 4), width=2)
                    r(tip - 1, 3, 3, 3, light)
                r((12, 10, 11, 12, 13, 14, 15)[frame], 2, 2, 6, WHITE)
            drift = (0, -3, -2, -1, 0, 1, 0)[frame] if lit else 0
            for x, y in ((4 + drift, 11), (7 - drift, 14)):
                panel(x, y, 16, 4, WHITE if lit else GREY)
    elif name in ("bell", "padlock"):
        if name == "padlock":
            # Lift the free end, then swing it around the left hinge. The
            # open silhouette stays readable when all motion is disabled.
            x = (1, 17, 17, 15, 11, 6, 2)[frame] if lit else 17
            y = 2 if not lit else int(frame == 1)
            reach = 8 if not lit else 7 if frame == 1 else 6
            left, right = sorted((7, x))
            r(left, y, right - left + 4, 4, INK)
            for stem, bottom in ((7, 8), (x, reach)):
                r(stem, y + 1, 4, bottom - y - 1, INK)
                r(stem + 1, y + 1, 2, bottom - y - 2, WHITE if lit else GREY)
            r(left + 1, y + 1, right - left + 2, 2, WHITE if lit else GREY)
            if lit and x < 15:
                r(18, 0, 1, 5, GOLD)
                r(16, 2, 5, 1, GOLD)
            panel(4, 7, 19, 11, GOLD if lit else WOOD)
            r(6, 9, 15, 6, TAN if lit else NAVY)
            dot(13, 10, 3, light)
            r(12, 10, 2, 5, light)
        else:
            # Swing the clapper, keeping the leads fixed.
            offset = (0, -4, -6, 3, 5, -2, 1)[frame] if lit else 0
            swing = -round(offset / 3)
            dot(13 + offset, 15, 3, INK)
            dot(13 + offset, 15, 2, light)
            dot(13, 7, 7, INK)
            dot(13, 7, 6, GOLD if lit else WOOD)
            poly(INK, (6, 6), (19, 6), (21 + swing, 12), (5 + swing, 12))
            poly(TAN if lit else WOOD, (7, 6), (18, 6), (19 + swing, 11), (7 + swing, 11))
            line(light, (10, 4), (10 + swing, 10), width=3)
            panel(4 + swing, 11, 19, 4, GOLD if lit else TAN)
            if lit:
                for x, d in ((5, -2), (21, 2)):
                    if frame and d * offset > 0:
                        x += d
                    line(INK, (x, 4), (x + d, 7), (x, 10), width=3)
                    line(light, (x, 4), (x + d, 7), (x, 10))
    elif name == "tuner":
        line(INK, (18, 7), (23, 1), width=3)
        line(ICE, (18, 7), (23, 1))
        panel(2, 6, 23, 11, NAVY)
        r(5, 9, 12, 4, light if lit else INK)
        for x in (8, 12, 16):
            r(x, 10, 1, 2, NAVY if lit else GREY)
        if lit:
            r(12 + (0, 1, 3, 2, 1, 1, 0)[frame], 9, 2, 4, glow)
        dot(21, 12, 2, WHITE)
    elif name in ("ticket", "sign", "vote", "sos"):
        panel(2, 2, 23, 14, paint if name == "ticket" else NAVY)
        if name in ("sign", "sos"):
            from battery_quest.island.island_parts import stamp

            if name == "sign":
                for x in (6, 19):
                    r(x, 0, 2, 3, INK)
                    r(x, 1, 1, 1, GREY)
                r(3, 3, 21, 1, edge)
            else:
                panel(6, 0, 7, 4, paint)
                panel(19, 0, 3, 4, GOLD)
                r(6, 15, 4, 2, INK)
                r(17, 15, 4, 2, INK)
                for y in range(6, 12, 2):
                    r(4, y, 2, 1, GREY)
                    r(21, y, 2, 1, GREY)
                r(8, 1, 3, 2, light)
                if lit:
                    # Paired signal arcs move away from the speaker grille.
                    shift = (1, 3, 2, 1, 0, 2, 1)[frame]
                    for x, side in ((shift, 1), (26 - shift, -1)):
                        line(GOLD, (x + side, 5), (x, 7), (x, 10), (x + side, 12))
                    r(20, 1, 1, 2, WHITE)
            inset = 4 if name == "sign" else 6
            r(inset, 4, 27 - 2 * inset, 10, light if lit else INK)
            text = "EXIT" if name == "sign" else "SOS"
            stamp(s, text, 14 - 2 * len(text), 6, deep if lit else GREY)
            r(4, 13, 19, 1, glow if lit else NAVY)
            if name == "sign" and lit:
                # A moving arrow under the lettering leads to the exit.
                x = 4 + frame * 2 if frame else 17
                r(4, 12, 19, 3, glow)
                r(x, 13, 6, 1, deep)
                r(x + 4, 12, 1, 3, deep)
                r(x, 3, 4, 1, WHITE)
        else:
            r(4, 4, 19, 10, WHITE if lit else GREY)
            if name in ("vote", "ticket") and lit and frame:
                # Stamp the ticket or ballot one stroke at a time.
                bend = min(frame, 2) * 2
                line(LEAF, (7, 8), (7 + bend, 8 + bend), width=2)
                if frame > 2:
                    dx = (1, 3, 5, 6)[frame - 3]
                    line(LEAF, (11, 12), (11 + dx, 12 - round(dx * 7 / 6)), width=2)
            elif lit:
                line(LEAF, (7, 8), (11, 12), (17, 5), width=2)
            else:
                r(8, 8, 9, 2, NAVY)
            if name == "ticket":
                for y in range(4, 14, 3):
                    r(19, y, 1, 2, WOOD)
                for x in (1, 22):
                    r(x, 7, 4, 4, INK)
                if lit and frame:
                    r(20, 2 + 2 * frame, 2, 2, GOLD)
            else:
                r(7, 0, 13, 3, glass)
                if frame:
                    r(6 + 2 * frame, 1, 3, 1, WHITE)
    elif name in ("crate", "stack"):
        # Stagger the two landings so a pair is readable from the first frame.
        drop = (5, 0, 1, 3, 5, 4, 5)[frame]
        if name == "stack":
            crate(2, (5, 1, 3, 5, 4, 5, 5)[frame])
            crate(15, drop)
            panel(0, 14, 27, 4, GREY)
        else:
            crate(8, drop)
            panel(4, 14, 19, 4, GREY)
        if frame in (4, 6):
            for x in ((14, 25) if name == "stack" else (6, 19)):
                r(x, 12 if frame == 4 else 13, 2, 1, light)
    elif name == "signpost":
        from battery_quest.island.island_parts import stamp

        panel(11, 2, 5, 16, WOOD)
        for j, (y, d) in enumerate(((1, 1), (8, -1))):
            chosen = route is None or j == route
            active = lit and chosen
            panel(5, y, 17, 7, (paint if j == 0 else BLUE) if chosen else NAVY)
            x = 21 if d == 1 else 5
            poly(INK, (x, y - 1), (x + d * 5, y + 3), (x, y + 7))
            stamp(s, "AB"[j], 7 if j == 0 else 17, y + 1, WHITE if chosen else GREY)
            if active:
                poly(glow, (x, y + 1), (x + d * 3, y + 3), (x, y + 5))
            r(12 if j == 0 else 6, y + 2, 9, 3, glow if active else INK)
            if active:
                r(12 + d * frame, y + 2, 3, 3, light)
    elif name in ("pump_driver", "extractor_driver"):
        if name == "pump_driver":
            panel(3, 2, 21, 14, "#396b59")
        else:
            panel(14, 0, 9, 7, "#426782")
            panel(2, 4, 22, 12, "#426782")
            r(16, 2, 5, 1, GREY)
        r(6, 15, 15, 2, GOLD)
        lamp(10, 8, 4)
        line(glow if lit else GREY, (14, 8), (19, 8), width=2)
        poly(WHITE if lit else GREY, (18, 5), (21, 8), (18, 11))
        if lit and frame:
            # A brief activity marker leaves the driver input continuously on.
            r(15, 12, frame, 1, GOLD)
    elif name in ("antenna", "downlink", "uplink"):
        panel(7, 14, 13, 4, GREY)
        poly(INK, (9, 14), (13, 4), (17, 14))
        for d in (-1, 1):
            if (name == "uplink" and d < 0) or (name == "downlink" and d > 0):
                continue
            if lit and frame:
                # Uplink and downlink travel one way. The radio broadcasts both ways.
                for dx, ink in ((4 + frame, CYAN), (frame, light)):
                    if dx >= 4:
                        x = 13 + d * dx
                        line(ink, (x, 2), (x + d * 2, 6), (x, 10), width=2)
                continue
            for dx in (6, 10):
                x = 13 + d * dx
                if lit or dx == 6:
                    color = (light if dx == 6 else CYAN) if lit else NAVY
                    line(color, (x, 2), (x + d * 2, 6), (x, 10), width=2)
                else:
                    r(x, 5, 2, 3, BLUE)
        lamp(13, 6)
    elif name == "curtain":
        panel(1, 0, 25, 18, "#253253")
        r(2, 2, 23, 1, GREY)
        r(2, 15, 23, 2, "#58527a")
        gap = (9, 3, 4, 5, 6, 8, 9)[frame] if lit else 0
        inset = 13 - gap
        if lit:
            # The light pool and the lifted drapes are readable even without motion.
            poly("#524169", (11, 3), (15, 3), (21, 14), (5, 14))
            poly(TAN, (12, 4), (14, 4), (18, 13), (8, 13))
            r(10, 13, 7, 2, GOLD)
            r(12, 13, 3, 1, WHITE)
            r(12, 4, 3, 2, WHITE)
        for side in (-1, 1):
            center = 13 + 9 * side
            if lit:
                # Each fold pulls toward its own tasseled tieback.
                outer = 13 + 11 * side
                poly("#581d3b", (outer, 3), (13 + gap * side, 3),
                     (13 + (gap + 2) * side, 9), (13 + (gap - 1) * side, 14), (outer, 14))
                line(PINK, (center, 4), (center + side, 9), (center, 13))
                r(center - 1, 10, 3, 1, GOLD)
            else:
                x = 2 if side == -1 else 13
                r(x, 3, 11, 12, "#682341")
                for fold in (1, 4, 8):
                    r(x + fold, 4, 2, 10, "#a74458")
                    r(x + fold + 1, 5, 1, 8, "#542040")
        r(3, 1, 21, 1, "#a87455")
        r(inset, 16, 27 - 2 * inset, 1, light if lit else "#85648b")
    elif name == "camera":
        # Keep the lens, grip and shutter separate even with no electrical glow.
        panel(1, 4, 25, 14, "#53778c")
        r(2, 5, 23, 1, "#a3c2cc")
        r(2, 15, 23, 2, "#2c435b")
        r(3, 6, 2, 9, "#324b66")
        panel(7, 1, 11, 6, "#314f69")
        r(9, 2, 7, 1, "#8fb0c0")
        r(20, 2, 4, 2, INK)
        r(21, 2, 2, 1, TAN if lit else GREY)
        r(20, 7, 4, 8, "#253851")
        for y in (8, 11, 14):
            r(21, y, 2, 1, "#7093aa")
        r(20, 6, 3, 2, GOLD if lit else NAVY)
        dot(12, 10, 7, INK)
        dot(12, 10, 6, "#8cabbc")
        dot(12, 10, 4, "#263c5d")
        line("#4e6e93", (9, 7), (13, 6), (16, 10), (13, 14), (9, 12))
        aperture = (4, 2, 3, 4, 4, 4, 4)[frame]
        if lit:
            dot(12, 10, aperture, glow)
            dot(12, 10, aperture - 1, light)
            r(11, 9, 2, 2, WHITE)
            if frame:
                x = (20, 20, 21, 22, 23, 24, 24)[frame]
                r(x - 2, 3, 5, 1, GOLD)
                r(x, 1, 1, 5, WHITE)
                r(7 + frame, 13, 2, 1, light)
        else:
            dot(12, 10, 2, INK)
            r(10, 7, 3, 1, "#7ea1ba")
            r(8, 9, 1, 3, "#5d86a7")
    elif name == "inspection_tag":
        panel(2, 13, 16, 5, NAVY)
        for x in (5, 12):
            r(x, 15, 3, 1, GREY)
        lift = (0, 1, 2, 2, 1, 0, 0)[frame]
        poly(INK, (4, 5 - lift), (18, 5 - lift), (23, 9 - lift), (18, 14 - lift), (4, 14 - lift))
        poly(GOLD if lit else NAVY, (5, 6 - lift), (18, 6 - lift), (21, 9 - lift),
             (18, 13 - lift), (5, 13 - lift))
        r(17, 9 - lift, 2, 1, INK if lit else GREY)
        if lit:
            r(10, 7 - lift, 2, 3, INK)
            r(10, 11 - lift, 2, 1, INK)
        elif route == 0:
            r(9, 9, 5, 1, WHITE)
    elif name == "recheck_gate":
        panel(1, 2, 25, 13, NAVY)
        r(3, 14, 13, 3, NAVY)
        for x in (5, 12):
            r(x, 15, 3, 1, GREY)
        r(3, 11, 21, 2, "#526b81")
        turn = ((11, 11), (17, 5), (24, 5))
        line("#526b81", *turn, width=2)
        if lit:
            r(3, 11, 10, 2, WHITE)
            line(GOLD, *turn, width=4)
            line(WHITE, *turn, width=2)
            if frame:
                x, y = ((6, 11), (9, 11), (13, 9), (15, 7), (18, 5), (22, 5))[frame - 1]
                r(x - 1, y - 1, 3, 3, TAN)
        elif route == 0:
            r(3, 11, 21, 2, ICE)
        r(3, 6, 3, 3, "#e0ad71")
        r(4, 6, 1, 2, WOOD)
    elif name in ("pack_one", "pack_two"):
        lift = (0, 2, 3, 2, 1, 0, 0)[frame]
        panel(2, 12, 23, 5, NAVY)
        for x in (5, 12, 19):
            r(x, 14, 3, 2, GREY)
        for x in (3, 14) if name == "pack_two" else (8,):
            panel(x, 5 - lift, 10, 8, glow if lit else deep)
            r(x + 2, 6 - lift, 2, 5, light if lit else GREY)
            r(x + 6, 9 - lift, 2, 2, INK if lit else NAVY)
    elif name in ("quaver", "pair", "drum"):
        if name == "drum":
            panel(4, 5, 19, 12, paint)
            for x in (7, 13, 19):
                line(WHITE, (x - 2, 7), (x, 14), (x + 2, 7))
            dip = (0, 0, 2, 1, 0, 0, 0)[frame]
            panel(3, 3 + dip, 21, 6, light)
            # Pivot at the handles. The sticks rebound as the drum skin relaxes.
            y = (6, 3, 8, 5, 2, 3, 5)[frame]
            for d in (-1, 1):
                tip = (13 + d * (3 if y >= 6 else 2), y)
                line(WOOD, (13 + d * 11, 0), tip, width=2)
                dot(*tip, 2, TAN if lit else WOOD)
        else:
            lift = (0, 0, 1, 1, 0, -1, 0)[frame]
            for x in ((7, 17) if name == "pair" else (10,)):
                panel(x + 1, 1 - lift, 4, 12, paint)
                lamp(x, 13 - lift)
            panel(8 if name == "pair" else 11, 1 - lift, 14 if name == "pair" else 10, 5, glow if lit else deep)
            if frame:
                y = 14 - 2 * frame
                r(4, y, 3, 1, WHITE)
                r(5, y - 1, 1, 3, GOLD)
    elif name == "heart":
        pulse = (0, 0, 1, 0, -1, 1, 0)[frame]
        for x in (9, 17):
            dot(x, 7, 6 + pulse, INK)
            dot(x, 7, 5 + pulse, paint)
        poly(INK, (4 - pulse, 10), (22 + pulse, 10), (13, 17))
        poly(glass, (6 - pulse, 8), (20 + pulse, 8), (13, 15))
        r(8, 4 - pulse, 3, 2, light)
        if frame:
            line(WHITE, (6, 9), (10, 9), (12, 6), (14, 12), (16, 9), (20, 9))
    elif name == "comet":
        if lit:
            drift = (0, 6, 4, 3, 2, 1, 0)[frame]
            for i, color in enumerate((CYAN, BLUE, PINK)):
                line(color, (9 + drift, 13 - i - drift // 2), (24, 7 - i * 3), width=2)
            lamp(9 + drift, 11 - drift // 2, 7)
            x = (17, 22, 21, 19, 18, 16, 17)[frame]
            r(x, 2, 1, 5, WHITE)
            r(x - 2, 4, 5, 1, WHITE)
        else:
            line(NAVY, (9, 12), (21, 4), width=3)
            line(GREY, (12, 10), (18, 6))
            lamp(9, 11, 6)
    elif name == "orbiter":
        for x, y in ((0, 10), (18, 1)):
            panel(x, y, 9, 7, BLUE if lit else NAVY)
            r(x + 1, y + 3, 7, 1, light)
            r(x + 4, y + 1, 1, 5, CYAN if lit else GREY)
            if lit:
                r(x + (frame or 4), y + 1, 1, 5, ICE)
        line(INK, (8, 13), (18, 4), width=3)
        dot(13, 9, 6, INK)
        dot(13, 9, 5, WHITE)
        lamp(13, 9)
        line(INK, (12, 6), (8, 2))
        dot(8, 2, 2, paint)
        if lit:
            r(7, 1, 2, 2, WHITE)
            dot(21, 13, 2, CYAN)
            r(21, 10, 1, 7, ICE)
            r(18, 13, 7, 1, ICE)
        r(15, 13, 3, 2, paint)
    elif name == "satellite":
        # Fold the solar wings against the body in the dark.
        width = (9, 4, 5, 7, 8, 9, 9)[frame] if lit else 4
        for x in (9 - width, 18):
            panel(x, 5, width, 9, BLUE if lit else NAVY)
            r(x + width // 2, 6, 1, 7, light)
            r(x + 1, 9, width - 2, 1, CYAN if lit else GREY)
        panel(9, 3, 9, 13, WHITE)
        r(12, 0, 3, 4, paint)
        lamp(13, 9)
    elif name == "rocket":
        for x, dx in ((9, -4), (17, 4)):
            poly(INK, (x, 7), (x + dx, 12), (x + dx, 16), (x, 14))
            r(x + dx - (2 if dx > 0 else -1), 12, 2, 2, paint)
        poly(INK, (8, 14), (8, 5), (13, 0), (18, 5), (18, 14))
        poly(WHITE, (9, 12), (9, 6), (13, 1), (17, 6), (17, 12))
        poly(paint, (10, 4), (13, 1), (16, 4))
        lamp(13, 8)
        r(10, 12, 7, 2, glow if lit else deep)
        r(10, 14, 7, 1, INK)
        if lit:
            poly(GOLD, (10, 15), (16, 15), (13, 17))
            r(12, 15, 3, 2, WHITE)
            plume = (3, 1, 2, 4, 6, 5, 4)[frame]
            for x in (9 - plume, 16):
                r(x, 16, plume, 2, GOLD)
                r(x + plume // 2, 15, 1, 2, WHITE)
    elif name == "shuttle":
        poly(INK, (2, 15), (2, 12), (13, 3), (24, 12), (24, 15))
        poly(WHITE, (3, 13), (13, 5), (23, 13))
        for x in (5, 18):
            panel(x, 4, 4, 12, GREY)
            r(x + 1, 3, 2, 2, INK)
            r(x + 1, 6, 2, 6, paint)
            if lit:
                flame = (3, 1, 2, 3, 2, 3, 3)[frame]
                r(x, 15, 4, flame, glow)
                r(x + 1, 15, 2, flame - 1, WHITE)
                if frame:
                    r(x + (frame % 3) - 1, 10, 2, 3, WHITE)
        panel(9, 3, 9, 12, WHITE)
        panel(11, 0, 5, 5, WHITE)
        r(10, 3, 7, 2, WHITE)
        panel(9, 5, 9, 5, glass)
        r(11, 6, 4, 2, light)
        r(12, 11, 3, 3, paint)
        panel(10, 14, 7, 3, glass)
    else:
        raise ValueError(f"Unknown fixture {name}")
    if unknown and not lit and name in SIGNAL_ART:
        # The electrical state is unresolved. Keep the fixture dark and use
        # the same question-mark vocabulary as the board and the Testbench.
        panel(20, 0, 7, 8, "#493757")
        r(22, 1, 3, 1, "#f7cd94")
        r(24, 2, 1, 2, "#f7cd94")
        r(23, 4, 1, 1, "#f7cd94")
        r(23, 6, 1, 1, "#f7cd94")
    if lit and name not in PIER_ART and name not in SIGNAL_ART:
        for x, y in ((2, 3), (24, 2)):
            # Keep the open shackle and the moving star unobscured.
            if (name == "padlock" and x == 2) or (name == "moon" and x == 24):
                continue
            r(x - 1, y, 3, 1, glow)
            r(x, y - 1, 1, 3, light)
