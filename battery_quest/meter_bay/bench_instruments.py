"""Pixel-art bench instruments for Signal Island. Controls use logical screen coordinates."""

from dataclasses import dataclass
from functools import partial
from math import atan2, ceil, cos, sin, tau

import pygame as pg

from battery_quest.common import board_buttons
from battery_quest.common.button_art import icon
from battery_quest.common.console import GOLD, INK, MINT, MUTED, WHITE, font
from battery_quest.island.island_art import FOAM, center
from battery_quest.island.island_parts import draw_button_lock
from battery_quest.island.island_pulse import CYAN, YELLOW, pulse
from battery_quest.meter_bay.bench_session import shifted_scale

PANEL = pg.Rect(938, 18, 324, 561)
POWER_SWITCH = pg.Rect(959, 94, 190, 34)
SCOPE_SELECT = pg.Rect(1156, 95, 84, 32)
SCOPE_LESS = pg.Rect(960, 436, 38, 39)
SCOPE_MORE = pg.Rect(1002, 436, 104, 39)
SCOPE_FREEZE = pg.Rect(1110, 436, 130, 39)
DARK, FACE, GRIP = "#08182b", "#1b334a", "#34526b"
LCD, LCD_INK = "#c6e5b5", "#18392f"
MODES = {"V": "DC voltage", "Ω": "Resistance", "mA": "DC current"}
MODE_KEYS = {mode: pg.Rect(962 + i * 95, 258, 86, 42) for i, mode in enumerate(MODES)}
DIV = 26
GRID = pg.Rect(970, 173, 10 * DIV, 6 * DIV)


def shell(c, scope, unlocked, select_mode, paused=False):
    """Stepped rubber bumper, recessed faceplate and tool switch."""
    trim, shadow = ("#79ced1", "#25758a") if scope else ("#ffc355", "#b86324")
    for inset, color in ((0, DARK), (3, shadow), (6, trim), (13, DARK), (16, FACE)):
        r = PANEL.inflate(-2 * inset, -2 * inset)
        edge = 10 if inset < 13 else 5
        c.box(r.inflate(-2 * edge, 0), color)
        c.box(r.inflate(0, -2 * edge), color)
        c.box(r.inflate(-edge, -edge), color)
    for x in (941, 1249):
        for y in (42, 508):
            c.box((x, y, 10, 48), shadow)
            for i in range(5):
                c.box((x, y + 4 + i * 9, 10, 4), trim)
    c.text("SCOPE" if scope else "MULTIMETER", 959, 49, 16, WHITE, True)
    c.box((959, 77, 281, 2), GRIP)
    if unlocked:
        title = "Meter" if scope else "Scope"
        c.button(SCOPE_SELECT, title if paused else title + " [4]",
                 partial(select_mode, "V" if scope else "Scope"), FOAM, INK,
                 picture="pause" if paused else None, muted=paused)
    else:
        for i in range(5):
            c.box((1168 + 14 * i, 106, 8, 12), DARK)


def power_switch(c, powered, action, pointer, paused=False):
    """Keep supply state visible while the player's pointer is on the breadboard."""
    face = POWER_SWITCH
    fill, ink = (MINT, INK) if powered else (GRIP, WHITE)
    if action is None:
        fill, ink = DARK, MINT if powered else FOAM
        c.box(face, fill, GRIP)
    else:
        c.button(face, "", action, fill, muted=paused)
        face = c.button_face(face)
        if paused:
            ink = FOAM
            fill = c.screen.get_at(face.center)
        if POWER_SWITCH.collidepoint(pointer):
            pg.draw.rect(c.screen, WHITE, face, 2)
    x, y = face.left + 22, face.centery
    pg.draw.circle(c.screen, ink, (x, y + 2), 9, 2)
    c.box((x - 4, y - 10, 9, 7), fill)
    c.box((x - 1, y - 11, 3, 12), ink)
    label = "Supply ON" if powered else "Supply OFF"
    center(c, label, (face.centerx, y), 15, ink)
    if action is None:
        draw_button_lock(c.screen, pg.Rect(face.right - 28, y - 7, 12, 15))
    elif paused:
        for dx in (20, 28):
            c.box((face.right - dx, y - 7, 5, 14), GOLD)
    else:
        center(c, "[P]", (face.right - 22, y), 14, ink)


# Seven segment LCD. Segment letters start at the top edge and go clockwise, then across.
DIGITS = dict(
    zip(
        "0123456789-OL",
        [
            "abcdef",
            "bc",
            "abdeg",
            "abcdg",
            "bcfg",
            "acdfg",
            "acdefg",
            "abc",
            "abcdefg",
            "abcdfg",
            "g",
            "abcdef",
            "def",
        ],
        strict=True,
    )
)
SEGMENT = [(6, 0), (21, 0), (24, 2), (21, 5), (6, 5), (3, 2)]


def digits(c, text, *, right=1174, top=181, scale=1):
    """Decimal points occupy only the gap between digits."""
    width = sum(11 if ch == "." else 34 for ch in text)
    factor = min(scale, 198 / width)
    x = right - width * factor
    for ch in text:
        if ch == ".":
            c.box((round(x - 1), top + round(40 * scale), round(7 * factor), round(7 * scale)), LCD_INK)
            x += 11 * factor
            continue
        for key, dx, dy in (
            ("a", 0, 0),
            ("b", 22, 0),
            ("c", 22, 21),
            ("d", 0, 42),
            ("e", 0, 21),
            ("f", 0, 0),
            ("g", 0, 21),
        ):
            bar = SEGMENT if key in "adg" else [(v, u) for u, v in SEGMENT]
            color = LCD_INK if key in DIGITS[ch] else "#bbdbae"
            pg.draw.polygon(c.screen, color,
                            [(round(x + (dx + u) * factor), top + round((dy + v) * scale)) for u, v in bar])
        x += 34 * factor


def supply_off_status(current_step, reading):
    """Keep the ammeter's setup feedback consistent in both display sizes."""
    if reading and reading.unit == "mA" and reading.fault_tip:
        return "Open loop"
    if not current_step:
        return "Supply off"
    return {"swap": "Reversed", "power": "Gap ready"}.get(current_step, "Check tips")


def compact_value(s):
    """Keep the same units, precision and status as the open instrument."""
    reading = s.read()
    if not s.powered and s.mode != "Ω":
        return s.mode, supply_off_status(s.current_step(), reading)
    if not reading:
        return s.mode, "Place black" if s.red else "Place red"
    if reading.error or reading.value is None:
        return s.mode, "OL" if reading.error.startswith("OL") else "Check tips"
    return "Saved" if s.logged else "Hold" if s.frozen else "Live", s.value_label(reading)


def compact_meter(c, rect, bay, hot):
    """Fit a working LCD and an instrument shortcut below the wide board."""
    s = bay.displayed
    mode, value = compact_value(s)
    scope = s.mode == "Scope"
    trim = "#79ced1" if scope else "#ffc355"
    board_buttons.draw(c, rect, "", trim, INK, hot=hot)
    face = rect.inflate(-15, -13).move(-1, -1)
    c.box(face, LCD, DARK)
    c.box((face.x + 1, face.y + 1, 73, face.h - 2), FACE)
    center(c, mode, (face.x + 38, face.centery), 16, MINT if mode == "Live" else WHITE)
    number, _, unit = value.partition(" ")
    if number and all(ch in DIGITS or ch == "." for ch in number) and not scope:
        text = font(17).render(unit, True, LCD_INK)
        width = round(sum(11 if ch == "." else 34 for ch in number) * .43)
        x = face.x + 185 + (width - text.get_width()) // 2
        digits(c, number, right=x, top=face.centery - 10, scale=.43)
        c.screen.blit(text, text.get_rect(midleft=(x + 4, face.centery)))
    else:
        size = 18 if font(18).size(value)[0] <= 211 else 15
        center(c, value, (face.x + 185, face.centery), size, LCD_INK)
    # A change travels along the case. Never flash or cover the reading itself.
    progress = min(bay.motion.progress(key, .32) for key in
                   ("red", "black", "mode", "supply", "frequency", "link", "logged", "frozen", "page"))
    if progress < 1 and not c.reduced_motion:
        c.box((face.x + round((face.w - 30) * progress), face.bottom, 30, 3), WHITE)
    for i in range(5):
        x = face.right - 17 + 3 * (2 - abs(2 - i))
        c.box((x, face.centery - 7 + i * 3, 5, 3), LCD_INK)


def socket(c, x, y, label, cable):
    """Draw a labeled instrument jack with an optional plugged-in lead."""
    center(c, label, (x, y - 34), 15, WHITE, True)
    for r, col in ((21, DARK), (18, "#738899"), (15, "#102134"), (8, DARK)):
        pg.draw.circle(c.screen, col, (x, y), r)
    if cable is None:
        return
    body, highlight = ("#cc3836", "#ff8169") if cable == "red" else ("#111525", "#586174")
    c.box((x - 6, y, 12, PANEL.bottom - y), DARK)
    c.box((x - 4, y, 8, PANEL.bottom - y), body)
    pg.draw.circle(c.screen, body, (x, y), 15)
    c.box((x - 10, y, 20, 24), body)
    c.box((x - 7, y - 6, 5, 22), highlight)
    for n in range(3):
        c.box((x - 8, y + 21 + n * 5, 16, 2), DARK)


def dial(c, mode, select_mode, knob=None, paused=False):
    """The three keys and the corresponding dial positions are both clickable."""
    origin = (1100, 385)
    for r, color in ((54, DARK), (50, "#5f788d"), (47, "#162435"), (39, GRIP)):
        pg.draw.circle(c.screen, color, origin, r)
    for i in range(24):
        angle = i * tau / 24
        x, y = int(1100 + 44 * cos(angle)), int(385 + 44 * sin(angle))
        c.box((x - 2, y - 2, 4, 4), "#7891a5")
    for i, key in enumerate(MODES):
        selected = mode == key
        color = GOLD if selected else "#506e87"
        x = MODE_KEYS[key].centerx
        if select_mode:
            action = partial(select_mode, key)
            locked = paused and not selected
            c.button(MODE_KEYS[key], key if locked else f"{key}   [{i + 1}]", action,
                     color, INK if selected else WHITE, muted=locked, picture="pause" if locked else None)
            c.targets.append((pg.Rect(1040 + 40 * i, 312, 40, 126), action))
        else:
            center(c, key, (x, 279), 20, GOLD if selected else FOAM, True)
        dx, dy = (i - 1) * 52, -39 if i != 1 else -65
        tip = (1100 + dx, 385 + dy)
        pg.draw.lines(c.screen, color, False, [(x, 305), (x, tip[1]), tip], 3)
        pg.draw.circle(c.screen, color, tip, 5)
        if selected:
            angle = (i - 1 if knob is None else knob) * atan2(52, 39)
            end = (1100 + round(32.5 * sin(angle)), 385 - round(32.5 * cos(angle)))
            pg.draw.line(c.screen, DARK, origin, end, 19)
            pg.draw.line(c.screen, GOLD, origin, end, 10)
    pg.draw.circle(c.screen, DARK, origin, 15)
    pg.draw.circle(c.screen, "#7090a7", origin, 10)
    pg.draw.circle(c.screen, GRIP, origin, 7)
    for x in (973, 1185):
        for i in range(5):
            c.box((x, 388 + 9 * i, 42, 4), DARK)


def jack_flow(c, mode, reading, t):
    """Join only the active jacks. Reversed current enters COM instead of mA."""
    if not reading or reading.error or not reading.value or mode == "V":
        return
    if mode == "Ω":
        # The test source in the meter drives current out of its red V Ω lead.
        start, end, tint = 1123, 1172, CYAN
        caption = "Test current out of red"
    elif reading.value > 0:
        start, end, tint = 1028, 1077, YELLOW
        caption = "Red in   ·   Black out"
    else:
        start, end, tint = 1077, 1028, YELLOW
        caption = "Black in   ·   Red out"
    path = ((start, 506), (end, 506))
    pg.draw.line(c.screen, DARK, *path, 13)
    pg.draw.line(c.screen, tint, *path, 2)
    pulse(c.screen, path, 0, tint, steady=True, radius=6)
    if not c.reduced_motion:
        pulse(c.screen, path, t / 2 % 1, tint, radius=4)
    c.box((993, 441, 214, 18), FACE)
    center(c, caption, (1100, 450), 15, tint)


def multimeter(c, mode, reading, select_mode, powered, current_step, t, knob=None, paused=False):
    """Draw the meter reading, selectable modes and lead sockets for the active mode."""
    c.box((960, 139, 280, 105), DARK)
    c.box((965, 144, 270, 95), LCD)
    c.box((965, 144, 270, 4), "#8eb18d")
    c.text(MODES[mode], 976, 152, 15, LCD_INK)
    c.text("AUTO", 1179, 152, 14, LCD_INK)
    c.box((975, 173, 250, 1), "#8eb18d")
    unit = mode
    if not powered and mode != "Ω":
        center(c, supply_off_status(current_step, reading).upper(), (1075, 205), 19, LCD_INK, True)
    elif reading is None:
        digits(c, "---")
    elif reading.error or reading.value is None:
        if mode == "Ω" and reading.error.startswith("OL"):
            digits(c, "OL")
        else:
            center(c, "CHECK", (1075, 205), 25, LCD_INK, True)
    else:
        value = reading.value
        if mode == "Ω" and round(value, 2) >= 1000:
            unit, value = "kΩ", value / 1000
        digits(c, f"{round(value, 2) or 0:.2f}")
    center(c, unit, (1200, 211), 25, LCD_INK)
    dial(c, mode, select_mode, knob, paused)
    c.box((966, 448, 268, 2), GRIP)
    socket(c, 1005, 506, "mA", "red" if mode == "mA" else None)
    socket(c, 1100, 506, "COM", "black")
    socket(c, 1195, 506, "V Ω", None if mode == "mA" else "red")
    jack_flow(c, mode, reading, t)


def scope_sample(reading, scale, x):
    """Read the trace at a horizontal distance in pixels from the left grid edge."""
    ms = x * scale / DIV
    voltage = reading.value + reading.amplitude * sin(tau * reading.frequency * ms / 1000 + reading.phase)
    return ms, voltage


@dataclass(frozen=True)
class ScopeMark:
    """A sample or exact turning point and its nearest screen pixel."""

    name: str
    pos: tuple[int, int]
    ms: float
    volts: float

    def hit(self, pointer):
        return pointer is not None and pg.Vector2(pointer).distance_squared_to(self.pos) <= 9 ** 2


def crowded_trace(reading, scale):
    """Each pair of peak rings needs at least two horizontal divisions."""
    return bool(reading and not reading.error and reading.amplitude and reading.frequency
                and 1000 / reading.frequency < 2 * scale)


def scope_marks(reading, scale):
    """Mark one high and one low only when the grid can show both distinctly."""
    if not reading or reading.error or not reading.amplitude or not reading.frequency:
        return ()
    period = 1000 * DIV / (reading.frequency * scale)
    if crowded_trace(reading, scale):
        return ()
    marks = []
    for name, fraction in (("High", .25), ("Low", .75)):
        dx = (fraction - reading.phase / tau) % 1 * period
        if dx > GRID.width:
            return ()
        ms, volts = scope_sample(reading, scale, dx)
        pos = GRID.left + round(dx), GRID.bottom - DIV - round(DIV * volts)
        marks.append(ScopeMark(name, pos, ms, volts))
    return tuple(marks)


def mark_voltage(volts):
    """Keep a third decimal for filtered signals so rounded endpoints explain the swing."""
    return f"{volts:.3f}" if round(volts, 3) != round(volts, 2) else f"{volts:.2f}"


def scope_point(reading, scale, pointer, marks):
    """Use the exact sample at a ring, even when its peak falls between pixels."""
    if not pointer or not reading or reading.error or reading.value is None:
        return None
    if mark := next((m for m in marks if m.hit(pointer)), None):
        return mark
    x, y = pointer
    if GRID.left <= x <= GRID.right and GRID.top <= y <= GRID.bottom:
        ms, volts = scope_sample(reading, scale, x - GRID.left)
        return ScopeMark("Cursor", (x, GRID.bottom - DIV - round(DIV * volts)), ms, volts)


def scope_gap(mark, cursor, reading):
    """Compare samples on this trace, independently of the saved reference."""
    if cursor is None or cursor.pos[0] == mark.pos[0]:
        value = mark_voltage(mark.volts) if mark.name != "Cursor" else f"{mark.volts:.2f}"
        return f"Marked   {mark.ms:.3f} ms   ·   {value} V"
    ms = abs(mark.ms - cursor.ms)
    volts = abs(mark.volts - cursor.volts)
    change = "<0.01" if 1e-9 < volts < .005 else f"{volts:.2f}"
    gap = f"Gap   {ms:.3f} ms   ·   {change} V"
    if reading.amplitude and reading.frequency:
        cycles = ms * reading.frequency / 1000
        count = "<0.01" if cycles < .01 else f"{cycles:.3g}"
        name = {"0.5": "Half a cycle", "1": "1 cycle"}.get(count, f"{count} cycles")
        gap += "   ·   " + name
    return gap


def cycle_ruler(c, cycles):
    """Mark equal periods from the trigger, leaving incomplete repeats open."""
    y = GRID.bottom - 2
    if cycles > GRID.width / DIV:
        center(c, "Zoom in with fewer ms/div", (GRID.centerx + 17, y - 11), 14, GOLD)
        return
    for i in range(ceil(cycles)):
        left = GRID.left + round(GRID.width * i / cycles)
        right = GRID.left + round(GRID.width * (i + 1) / cycles)
        if right > GRID.right:
            for x in range(left + 2, GRID.right - 5, 8):
                pg.draw.line(c.screen, GOLD, (x, y), (min(x + 4, GRID.right - 5), y), 2)
            end = GRID.right
            pg.draw.lines(c.screen, GOLD, False, [(end - 5, y - 4), (end, y), (end - 5, y + 4)], 2)
            if not i:
                center(c, "Partial cycle", (GRID.centerx, y - 12), 14, GOLD)
            break
        color = MINT if i % 2 == 0 else FOAM
        bracket = [(left + 2, y - 4), (left + 2, y), (right - 2, y), (right - 2, y - 4)]
        pg.draw.lines(c.screen, color, False, bracket, 2)
        if right - left >= 100:
            # Leave space for the 0 V label when the grid spans 2½ periods.
            label_x = max(GRID.left + 62, (left + right) // 2)
            center(c, "1 cycle", (label_x, y - 12), 14, color)


def draw_trace(screen, reading, scale, zero):
    """Keep at least twenty samples per period, even at the widest time setting."""
    cycles_per_pixel = reading.frequency * scale / (1000 * DIV) if reading.amplitude else 0
    samples = max(1, ceil(20 * cycles_per_pixel))
    heights = [
        round(DIV * scope_sample(reading, scale, i / samples)[1])
        for i in range(GRID.width * samples + 1)
    ]
    if samples <= 2:
        points = [(GRID.left + round(i / samples), zero - h) for i, h in enumerate(heights)]
        pg.draw.lines(screen, MINT, False, points, 2)
        return
    # At 100 cycles in 260 pixels, rounding each sample to a screen pixel
    # paints a solid block. Draw at sample resolution before reducing the width.
    area = pg.Rect(GRID.left, GRID.top, GRID.width + 1, zero - GRID.top + 1)
    trace = pg.transform.scale(screen.subsurface(area), (area.width * samples, area.height))
    points = [(i + samples // 2, zero - area.top - h) for i, h in enumerate(heights)]
    pg.draw.lines(trace, MINT, False, points, samples // 2)
    screen.blit(pg.transform.smoothscale(trace, area.size), area)


def plot(c, reading, t, scale, frozen, pointer, reference=None, anchor=None):
    """Keep a fixed trigger. Animate the scan, never the signal's frequency."""
    grid = GRID
    c.box((960, 139, 280, 200), DARK)
    valid = reading is not None and not reading.error and reading.value is not None
    # All the bay's signals fit between 0 and 5 V. Keep the same vertical
    # scale at both tips so a divider really does halve the trace height.
    zero = grid.bottom - DIV
    marks = scope_marks(reading, scale) if frozen else ()
    cursor = scope_point(reading, scale, pointer, marks)
    if anchor and (not cursor or cursor.pos[0] == anchor.pos[0]):
        cursor = anchor
    if cursor:
        c.text("Mark" if cursor is anchor else cursor.name, 969, 146, 15, GOLD, True)
        center(c, f"{cursor.ms:.3f} ms", (1085, 155), 15, WHITE)
        value = mark_voltage(cursor.volts) if cursor.name != "Cursor" else f"{cursor.volts:.2f}"
        center(c, f"{value} V", (1191, 155), 15, MINT, True)
    else:
        c.text("CH1", 969, 146, 15, MINT, True)
        center(c, "1 V/div", (1082, 155), 15, WHITE)
        center(c, f"{scale:g} ms/div", (1183, 155), 15, WHITE)
    for x in range(grid.left, grid.right + 1, DIV):
        pg.draw.line(c.screen, "#214455", (x, grid.top), (x, grid.bottom))
    for y in range(grid.top, grid.bottom + 1, DIV):
        color = "#608da0" if y == zero else "#214455"
        pg.draw.line(c.screen, color, (grid.left, y), (grid.right, y))
    pg.draw.polygon(c.screen, GOLD, [(963, zero - 5), (973, zero), (963, zero + 5)])
    c.text("0 V", grid.left + 4, zero + 4, 14, GOLD)
    if not valid:
        c.box((989, 232, 222, 38), DARK)
        center(c, "Connect both probes" if reading is None else "No trace", (1100, 251), 17, FOAM)
        return
    if reference:
        reference.draw_reference(c.screen, zero)
        reference.draw_key(c, cursor.ms if cursor else None)
    draw_trace(c.screen, reading, scale, zero)
    for mark in marks:
        x, y = mark.pos
        color = GOLD if mark.name == "High" else CYAN
        pg.draw.circle(c.screen, DARK, mark.pos, 8)
        pg.draw.circle(c.screen, color, mark.pos, 7, 2)
        c.box((x - 2, y - 2, 5, 5), color)
    if anchor:
        x, y = anchor.pos
        for i in range(grid.top, zero, 8):
            c.box((x - 1, i, 2, 4), WHITE)
        pg.draw.polygon(c.screen, WHITE, ((x - 5, grid.top), (x + 5, grid.top), (x, grid.top + 5)))
        pg.draw.rect(c.screen, WHITE, (x - 5, y - 5, 11, 11), 2)
    if cursor:
        x, y = cursor.pos
        pg.draw.line(c.screen, GOLD, (x, grid.top), (x, zero))
        if reference:
            reference.mark_sample(c.screen, x, cursor.ms, zero, y)
        pg.draw.circle(c.screen, DARK, (x, y), 6)
        pg.draw.circle(c.screen, GOLD, (x, y), 4)
    elif not frozen and not c.reduced_motion:
        dx = grid.width * (t / 2 % 1)
        _, voltage = scope_sample(reading, scale, dx)
        pg.draw.circle(c.screen, WHITE, (grid.left + round(dx), zero - round(DIV * voltage)), 4)


def scope_status(c, valid, frozen, logged):
    """Keep the capture state visible while the cursor replaces the grid labels."""
    box = pg.Rect(1049, 39, 103, 32)
    c.box(box, DARK)
    if not valid:
        center(c, "NO TRACE", box.center, 14, FOAM, True)
        return
    x, y = box.x + 13, box.centery
    if logged:
        title, ink = "LOGGED", FOAM
        pg.draw.lines(c.screen, ink, False, ((x - 6, y), (x - 2, y + 4), (x + 6, y - 5)), 3)
    elif frozen:
        title, ink = "FROZEN", GOLD
        for dx in (-6, 2):
            c.box((x + dx, y - 6, 4, 12), ink)
    else:
        title, ink = "LIVE", MINT
        pg.draw.polygon(c.screen, ink, ((x - 5, y - 7), (x + 6, y), (x - 5, y + 7)))
    center(c, title, (box.centerx + 11, y), 15, ink, True)


def oscilloscope(c, reading, t, scale, frozen, cycle_scale, toggle_freeze, logged, pointer,
                 reference=None, anchor=None, moving=False):
    """Draw the trace, time base, freeze controls and probe connections."""
    plot(c, reading, t, scale, frozen or logged, pointer, reference, anchor)
    valid = reading is not None and not reading.error and reading.value is not None
    scope_status(c, valid, frozen, logged)
    c.box((960, 348, 280, 82), DARK)
    for i, label in enumerate(("Peak to peak", "Frequency", "Period")):
        c.text(label, 971, 352 + 25 * i, 15, FOAM)
    values = ["—", "—", "—"]
    if valid:
        values[0] = f"{2 * reading.amplitude:.2f} V"
        if reading.frequency and reading.amplitude:
            values[1] = f"{reading.frequency:g} Hz"
            values[2] = f"{1000 / reading.frequency:.2f} ms"
        else:
            values[1] = "DC"
    for i, value in enumerate(values):
        center(c, value, (1179, 362 + 25 * i), 15, WHITE, True)
    if logged:
        center(c, "Recorded trace", (1100, 455), 16, MINT, True)
    elif cycle_scale is None:
        # In a guide example Space turns the page. Show the scope state without a shortcut.
        span = SCOPE_LESS.union(SCOPE_MORE)
        c.box(span, DARK, GRIP)
        center(c, f"{scale:g} ms/div", span.center, 16, FOAM)
        center(c, "Frozen" if frozen else "Live wave", SCOPE_FREEZE.center, 16, GOLD if frozen else MINT)
    else:
        paused = frozen or moving
        if paused or shifted_scale(scale, -1) != scale:
            c.button(SCOPE_LESS, "" if paused else "<", partial(cycle_scale, -1), FOAM, INK, muted=paused)
        else:
            c.box(SCOPE_LESS, DARK, GRIP)
            center(c, "<", SCOPE_LESS.center, 16, MUTED)
        if paused:
            # Keep the full width of the neighboring display for the ms/div value.
            bars = icon("pause")
            c.screen.blit(bars, bars.get_rect(center=SCOPE_LESS.center))
        scale_text = f"{scale:g} ms/div"
        if paused or shifted_scale(scale, 1) != scale:
            c.button(SCOPE_MORE, scale_text if paused else scale_text + " >", cycle_scale, FOAM, INK, muted=paused)
        else:
            c.box(SCOPE_MORE, DARK, GRIP)
            center(c, scale_text, SCOPE_MORE.center, 16, FOAM)
        caption = "Resume [Space]" if frozen else "Freeze [Space]"
        c.button(
            SCOPE_FREEZE,
            "Freeze" if moving else caption,
            toggle_freeze,
            GOLD if frozen else MINT,
            INK,
            picture="pause" if moving else None,
            muted=moving,
        )
    duration_ms = GRID.width / DIV * scale
    span = f"{duration_ms:g} ms across"
    if valid and reading.amplitude and reading.frequency:
        cycles = reading.frequency * duration_ms / 1000
        if (frozen or logged) and crowded_trace(reading, scale):
            # The footer already gives the cycle count. Keep both voltages readable without overlapping rings.
            high = mark_voltage(reading.value + reading.amplitude)
            low = mark_voltage(reading.value - reading.amplitude)
            center(c, f"High {high} V", (1062, GRID.bottom - 12), 14, GOLD)
            center(c, f"Low {low} V", (1174, GRID.bottom - 12), 14, CYAN)
        else:
            cycle_ruler(c, cycles)
        span += f"   ·   {cycles:g} {'cycle' if cycles == 1 else 'cycles'}"
    center(c, span, (1100, 492), 15, FOAM)
    socket(c, 1030, 549, "Ground", "black")
    socket(c, 1170, 549, "Signal", "red")


def draw_instrument(
    c,
    mode,
    reading,
    t,
    *,
    powered,
    scope_unlocked,
    scale,
    frozen,
    select_mode,
    toggle_power,
    cycle_scale,
    toggle_freeze,
    logged,
    pointer,
    current_step,
    reference=None,
    anchor=None,
    knob=None,
    moving=False,
):
    """Render one tool. The bench owns probe positions, power and the measured value."""
    scope = mode == "Scope"
    paused = moving or frozen
    shell(c, scope, scope_unlocked and not logged, select_mode, paused)
    power_switch(c, powered, None if logged else toggle_power, pointer, paused)
    if scope:
        oscilloscope(c, reading, t, scale, frozen, cycle_scale, toggle_freeze, logged, pointer,
                     reference, anchor, moving)
    else:
        multimeter(c, mode, reading, None if logged else select_mode, powered, current_step, t, knob, paused)
