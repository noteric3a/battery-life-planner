"""One-page illustrated field notes. Only the electrical junctions matter."""

from dataclasses import dataclass
from functools import partial

import pygame as pg

from battery_quest.common import board_text
from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.island import drawing_motion as motion
from battery_quest.island.island_art import DEEP, EDGE, FOAM, GUIDE, SEA, SUN, center, shark, wrap
from battery_quest.island.island_gauges import scale_bar
from battery_quest.island.island_labs import FIRST_LAB
from battery_quest.island.island_meter import LIVE, W_SIGNAL, sample, tip_to_ground, volts, wave_time
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_pulse import PURPLE, YELLOW, pulse, spark
from battery_quest.island.island_scenery import PIER, dock_view, lesson_frame
from battery_quest.island.pier_instruments import radio

# Points are on a local grid so a dot always lands exactly on its branch.
# Each edge is a resistor, an LED or a plain conductor.
DRAWINGS = (
    (
        {"5 V": (0, 2), "a": (2, 2), "b": (4, 2), "0 V": (6, 2)},
        ("5 V/a/100 Ω", "a/b/470 Ω/-1", "a/b/1 kΩ/1", "b/0 V/LED"),
    ),
    (
        {"5 V": (0, 2), "a": (2, 2), "M": (4, 2), "0 V": (6, 2)},
        ("5 V/a/1 kΩ", "a/M/1 kΩ", "M/0 V/1 kΩ/-1", "M/0 V/1 kΩ/1"),
    ),
    (
        {"5 V": (0, 1), "M": (3, 1), "W": (6, 1), "0 V": (3, 4)},
        ("5 V/M/10 kΩ", "M/W/10 kΩ", "M/0 V/10 kΩ"),
    ),
    (
        {
            "5 V": (3, 0),
            "M": (1, 2),
            "b": (5, 2),
            "0 V": (3, 4),
            "c": (1, 0),
            "d": (5, 0),
            "e": (1, 4),
            "f": (5, 4),
        },
        ("5 V/c", "5 V/d", "c/M/1 kΩ", "M/e/1 kΩ", "d/b/10 kΩ", "b/f/10 kΩ", "M/b/330 Ω", "e/0 V", "f/0 V"),
    ),
)

NOTES = (
    "In this example the paths rejoin at A. The lower resistance lets more current through the 470 Ω branch.",
    "Red stays at M. Click 5 V or 0 V to move black. Why does the sign change when black is higher?",
    "Click the top or bottom of the yellow wave to hold both readings. M swings a third as far as W.",
    "Can the meter still see the load if a wire joins the two taps?",
    "Pin 7 takes +5 V, pin 4 takes −5 V from Z and pin 3 senses the divider. Feed 6 back to 2. Leave 1, 5 and 8 free.",
)


def resistor_path(a, b):
    """Use the same path for the visible symbol and the moving marker."""
    x, y = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    dx = (b[0] > a[0]) - (b[0] < a[0])
    dy = (b[1] > a[1]) - (b[1] < a[1])
    zig = [(-27, 0)] + [(i * 7, (-1) ** i * 8) for i in range(-3, 4)] + [(27, 0)]
    return [a, *((x + dx * u + dy * v, y + dy * u + dx * v) for u, v in zig), b]


MIXER_FLAT, MIXER_OPEN, MIXER_READY = range(3)
MIXER_CASES = tuple(pg.Rect(493 + 215 * i, 163, 204, 42) for i in range(3))
SCOPE_LIVE = pg.Rect(991, 250, 97, 24)
REPAIR = pg.Rect(760, 71, 209, 46)
TO_BOARD = pg.Rect(981, 71, 198, 46)
GAIN = pg.Rect(949, 160, 203, 44)
AMPLIFIER = pg.Rect(759, 347, 85, 60)
BRIDGE_CENTER = pg.Rect(745, 382, 116, 40)
PROBE_KEYS = {
    22: tuple(pg.Rect(587 + i * 171, 222, 160, 40) for i in range(2)),
    23: tuple(pg.Rect(493 + i * 215, 222, 204, 40) for i in range(3)),
}


def compare_gain(g):
    """Switch gain examples and restart the animated signal comparison."""
    g.gain_demo = not g.gain_demo
    g.lab_started = g.now


def lab_key(g, key, index):
    """Use the visible keycaps even if another input arrives before the next frame."""
    n = g.number
    if key in (pg.K_RETURN, pg.K_KP_ENTER):
        g.c.press(TO_BOARD.center)
        g.back()
    elif key == pg.K_r and g.can_repair:
        g.c.press(REPAIR.center)
        g.start_repair()
    elif key == pg.K_t and n in (21, 22, 24):
        if n == 21:
            g.c.press(REEF_LINK.center)
            g.toggle_reef_gap()
        elif n == 22:
            g.c.press(TIDE_WIRE.center)
            g.toggle_tide_wire()
        else:
            g.c.press(BRIDGE_LOAD.center)
            g.bridge_example.toggle()
    elif n == 22 and key == pg.K_v:
        probe = int(g.lesson_probe == LIVE)
        g.c.press(PROBE_KEYS[n][probe].center)
        g.lesson_probe = g.probes[probe]
    elif n == 23 and key in (pg.K_v, pg.K_UP, pg.K_DOWN):
        probe = (pg.K_v, pg.K_UP, pg.K_DOWN).index(key)
        g.c.press(PROBE_KEYS[n][probe].center)
        g.lesson_probe = g.probes[probe]
    elif n == 24 and key in (pg.K_v, pg.K_g):
        ground = key == pg.K_g
        g.c.press(BRIDGE_REFERENCE[ground].center)
        g.bridge_example.ground = ground
    elif index is not None and index < 3 and n in (23, 24):
        if n == 23:
            g.c.press(MIXER_CASES[index].center)
            g.mixer_stage = index
        else:
            g.c.press(BRIDGE_LINKS[index].center)
            g.bridge_example.select(index)
    elif n == 25 and key == pg.K_g:
        g.c.press(GAIN.center)
        compare_gain(g)


def mixer_output(stage):
    """Equal resistors average the connected sources. An open branch contributes nothing."""
    if stage == MIXER_FLAT:
        return 5, 0  # Both inputs wired to +5 V.
    count = 2 if stage == MIXER_OPEN else 3
    return 5 / count, W_SIGNAL[1] / count


def mixer_preview(c, instant, stage, held=None):
    """Keep both graphs at the same volts per pixel through all three stages of the repair."""
    t = instant % 4
    output = mixer_output(stage)
    source = "W unplugged" if stage == MIXER_FLAT else "W input"
    for left, reading, name, tint in (
        (523, W_SIGNAL, source, SUN),
        (934, output, "M output", MINT),
    ):

        def point(s, left=left, reading=reading):
            """Map a time sample to the scope trace using the display's voltage scale."""
            return left + round(45 * s), 495 - round(16 * volts(reading, s))

        center(c, f"{name}   {sample(reading, t):.2f} V", (left + 90, 386), 16, tint)
        for value in (5, 2, 0, -2):
            y = 495 - 16 * value
            center(c, f"{value} V", (left - 25, y), 14, FOAM)
            pg.draw.line(c.screen, FOAM if value == 0 else EDGE, (left, y), (left + 180, y))
        x, y = point(t)
        pg.draw.line(c.screen, EDGE, (x, 407), (x, 534), 2)
        pg.draw.lines(c.screen, tint, False, [point(i / 45) for i in range(181)], 3)
        pg.draw.circle(c.screen, WHITE, (x, y), 5)
        motion.sample_ring(c, left, 4 * stage + (held or 0), (x, y), tint)
        center(c, f"{2 * reading[1]:.2f} V peak to peak", (left + 90, 555), 15, tint)
    equation = ("(5 V + 5 V) / 2", "(5 V + W) / 2", "(5 V + W) / 3")[stage]
    result = f"W = {sample(W_SIGNAL, t):+.2f} V      M = {equation} = {sample(output, t):.2f} V"
    center(c, result, (810, 597), 16, SUN)


REEF_LINK = pg.Rect(905, 220, 210, 44)
REEF_BRANCH = pg.Rect(678, 433, 249, 64)
TIDE_WIRE = pg.Rect(929, 222, 137, 40)
TIDE_BRANCH = pg.Rect(844, 435, 267, 78)


def reef_controls(g):
    """Compare the working shell with the open branch on the starter board."""
    c = g.c
    shell = next(m for m in g.level.modules if m.led)
    image = pixel_part(shell, (True, 0, (True, not g.reef_gap)), 3)
    c.screen.blit(image, image.get_rect(center=(574, 242)))
    result = "1 path   •   570 Ω" if g.reef_gap else "2 paths   •   419.73 Ω"
    center(c, result, (758, 242), 19, WHITE)
    title = "Reconnect 1 kΩ [T]" if g.reef_gap else "Open 1 kΩ [T]"
    c.button(REEF_LINK, title, g.toggle_reef_gap, GOLD, INK)
    c.targets.append((REEF_BRANCH, g.toggle_reef_gap))
    if REEF_BRANCH.collidepoint(g.pointer):
        pg.draw.rect(c.screen, GOLD, REEF_BRANCH, 2)


def tide_readings(bypass):
    """Return series current, upper branch current (mA) and the voltage at M (V)."""
    branches = 1 if bypass else 2
    lower_kohms = 1 / branches
    series_ma = 5 / (2 + lower_kohms)
    return series_ma, series_ma / branches, series_ma * lower_kohms


def idle_branch(c, a, b, end):
    """The damaged starter puts both ends of the lower resistor on ground."""
    x, y = a
    pg.draw.lines(c.screen, FOAM, False, [*resistor_path(a, b), end], 3)
    center(c, "1 kΩ   •   0 mA", ((x + b[0]) // 2, y - 26), 15, SUN)
    pg.draw.lines(c.screen, GOLD, False, (a, (x, y + 25), (b[0], y + 25), b), 4)
    for p in a, b:
        pg.draw.circle(c.screen, GOLD, p, 6)


def divider_preview(c, points, probe, bypass):
    """Keep red on M while a player moves the black probe or changes one wire."""
    high = probe.black == "+"
    contact = "5 V" if high else "0 V"
    travel = motion.pose(c, "reference", high, .55)
    for pin, direction, color, sign in (("M", -1, "#c33731", "+"), (contact, 1, "#111927", "−")):
        x, y = points[pin]
        if pin == contact:
            # The destination is marked immediately. Carry the handle under
            # the resistor labels so neither probe ever covers the reading.
            pg.draw.circle(c.screen, WHITE, (x, y), 10, 2)
            x = round(points["0 V"][0] + (points["5 V"][0] - points["0 V"][0]) * travel)
            lift = min(1, 8 * travel, 8 * (1 - travel))
            y += round(85 * lift)
        end = x + 32 * direction, y + 32
        pg.draw.line(c.screen, WHITE, (x, y), end, 8)
        pg.draw.line(c.screen, color, (x, y), end, 5)
        pg.draw.circle(c.screen, WHITE, end, 14)
        pg.draw.circle(c.screen, color, end, 12)
        center(c, sign, end, 17, WHITE)
    current, _, voltage = tide_readings(bypass)
    center(c, f"2 kΩ in series    •    {current:.2f} mA", (705, 333), 16, FOAM)
    difference = round(voltage - (5 if high else 0), 2)
    reading = f"{difference:g}".replace("-", "−")
    result = f"{round(voltage, 2):g} V − {contact} = {reading} V"
    center(c, f"Red minus black      {result}", (810, 547), 18, MINT)
    motion.jumper(c, "tide wire", bypass, ((899, 403), (899, 498), (1091, 498), (1091, 473)))


BRIDGE_LINKS = tuple(pg.Rect(469 + 151 * i, 163, 143, 42) for i in range(3))
BRIDGE_LOAD = pg.Rect(928, 163, 223, 42)
BRIDGE_REFERENCE = (pg.Rect(600, 214, 176, 38), pg.Rect(830, 214, 176, 38))


@dataclass
class BridgeExample:
    """Compare a resistor, jumper and open gap using the two dividers in the drawing."""

    link: int = 0
    changed: bool = False
    ground: bool = False

    def select(self, index):
        self.link = index

    def toggle(self):
        self.changed = not self.changed

    def cycle(self):
        self.select((self.link + 1) % len(BRIDGE_LINKS))

    def readings(self):
        """Combine each divider's open-circuit voltage and Thévenin resistance."""
        lower = 10000 if self.changed else 1000
        left = 5 * lower / (1000 + lower)
        right = 2.5
        left_ohms = 1000 * lower / (1000 + lower)
        right_ohms = 5000  # 10 kΩ in parallel with 10 kΩ
        link = (330, 0, None)[self.link]
        amps = 0 if link is None else (left - right) / (left_ohms + link + right_ohms)
        left -= amps * left_ohms
        # Both probe tips on an ideal wire share one node, including at nonzero current.
        right = left if link == 0 else right + amps * right_ohms
        return left, right, amps * 1000

    def measure(self, left, right):
        """The red lead stays on the left tap. Black can use the right tap or 0 V."""
        return sample((left - (0 if self.ground else right), 0), 0)

    def controls(self, c):
        for i, name in enumerate(("330 Ω", "Wire", "Gap")):
            colors = (MINT, INK) if self.link == i else (TILE, WHITE)
            c.button(BRIDGE_LINKS[i], f"{name}   [{i + 1}]", partial(self.select, i), *colors)
        action = "Lift cargo" if self.changed else "Add cargo"
        c.button(BRIDGE_LOAD, f"{action}   [T]", self.toggle, GOLD, INK)
        for ground, label in enumerate(("Black to right [V]", "Black to 0 V [G]")):
            active = ground == self.ground
            c.button(BRIDGE_REFERENCE[ground], label, partial(setattr, self, "ground", bool(ground)),
                     MINT if active else TILE, INK if active else WHITE, active=active)

    def draw_weight(self, c):
        """Show the physical input separately from the meter reading."""
        c.box((119, 558, 90, 9), "#88a9b7")
        c.box((129, 567, 70, 9), SEA)
        c.box((126, 576, 76, 4), EDGE)
        load = motion.pose(c, "scale cargo", self.changed, .24)
        if load:
            top = 529 - round(18 * (1 - load))
            c.box((143, top, 42, 29), "#7c5034", INK)
            c.box((146, top + 3, 36, 24), "#c98a4c")
            c.box((161, top + 3, 6, 24), "#f4c581")
        c.text("Cargo scale", 225, 529, 21, SUN)
        c.text("Cargo on" if self.changed else "Empty", 225, 557, 17, WHITE)
        c.text("Resistance change exaggerated", 103, 591, 16, FOAM)

    def draw(self, c, points, phase):
        left, right, current = self.readings()
        a, b = points["M"], points["b"]
        x, y = (a[0] + b[0]) // 2, a[1]
        label = ("330 Ω", "Bare wire", "Open gap")[self.link]
        center(c, label, (x, y - 26), 16, SUN)
        if self.link == 2:
            for node, end in ((a, x - 23), (b, x + 23)):
                pg.draw.line(c.screen, FOAM, node, (end, y), 3)
                pg.draw.circle(c.screen, SUN, (end, y), 6, 2)
        else:
            path = resistor_path(a, b) if not self.link else [a, b]
            pg.draw.lines(c.screen, FOAM, False, path, 4)
            if not self.link:
                center(c, "F1", (x - 88, y + 20), 15, FOAM)
                center(c, "F2", (x + 88, y + 20), 15, FOAM)
            if current:
                pulse(c.screen, ((x + 32, y), b) if c.reduced_motion else path, phase - 2,
                      steady=c.reduced_motion, resistors=() if self.link else ((1, len(path) - 2),))
        center(c, f"{current:.2f} mA" + ("   left to right" if current else "   across the bridge"),
               (x, y + 45), 16, YELLOW if current else FOAM)

        # Draw the meter leads over the schematic. Only their circled ends touch a node.
        black = points["0 V"] if self.ground else b
        far = x + 115
        red_lead = [(x - 75, 315), (x - 115, 315), (x - 115, y - 36), a]
        black_lead = [(x + 75, 315), (far, 315), (far, y - 36), b]
        if self.ground:
            black_lead = [(x + 75, 315), (far, 315), (far, 492), (x, 492), black]
        for lead, tint in ((red_lead, RED), (black_lead, "#91bcf7")):
            pg.draw.lines(c.screen, INK, False, lead, 8)
            pg.draw.lines(c.screen, tint, False, lead, 4)
            node = lead[-1]
            pg.draw.circle(c.screen, tint, node, 9)
            pg.draw.circle(c.screen, DEEP, node, 6)
            pg.draw.circle(c.screen, SUN, node, 4)
        center(c, "Left tap", (a[0] - 58, y + 3), 16, RED)
        center(c, "Right tap", (b[0] + 58, y + 3), 16, "#91bcf7" if not self.ground else FOAM)
        c.box((x - 92, 282, 184, 67), "#be6423")
        c.box((x - 90, 284, 180, 62), GOLD)
        c.box((x - 60, 289, 120, 52), "#092a31", INK)
        for sign, tint in ((-1, "#d53941"), (1, "#141b32")):
            socket = x + sign * 75, 315
            pg.draw.circle(c.screen, tint, socket, 11)
            pg.draw.circle(c.screen, DEEP, socket, 6)
            center(c, "+" if sign < 0 else "−", socket, 14, WHITE)
        center(c, "Left − 0 V" if self.ground else "Left − right", (x, 302), 14, FOAM)
        center(c, f"{self.measure(left, right):.2f} V", (x, 325), 20, MINT)
        motion.seat(c, "bridge", self.link, (x - 36, y - 14, 72, 28))
        motion.seat(c, "load", self.changed, (a[0] - 15, y + 42, 30, 56))
        motion.seat(c, "meter", self.link * 4 + self.changed * 2 + self.ground, (x - 56, 313, 112, 24), MINT)
        motion.sample_ring(c, "bridge reference", self.ground, black, "#91bcf7")
        if self.changed:
            notes = ("Current now crosses 330 Ω. The two taps are no longer equal.",
                     "The wire keeps both taps equal, even while it carries current.",
                     "The gap stops current. Each tap keeps its own divider voltage.")
        else:
            notes = ("The taps match at 2.50 V. No current crosses the 330 Ω link.",
                     "The wire joins both taps. Each is at 2.50 V.",
                     "Even without a link, the two dividers give the same voltage.")
        center(c, notes[self.link], (810, 597), 16, SUN)


def diagram(c, n, elapsed, preview=LIVE, bridge=None, *, bypass=False, mixer=MIXER_READY, reef_gap=False):
    """Animate the example circuit, independent of the player's current wiring."""
    if n == 3 and bridge is None:
        bridge = BridgeExample()
    coords, edges = DRAWINGS[n]
    points = {k: (515 + 96 * x, 263 + 70 * y) for k, (x, y) in coords.items()}
    # Branches in one stage light together. Reserve a stage for a live bridge.
    flow_across = bridge and bridge.changed and bridge.link != 2
    stages = (
        (0, 1, 1, 2),
        (0, 1, 2, 2),
        ((None, None, None), (0, 1, None), (0, 1, 1))[mixer],
        (0, 0, 1, 3, 1, 3, None, 4, 4) if flow_across else (0, 0, 1, 2, 1, 2, None, 3, 3),
    )[n]
    count = 1 + max((s for s in stages if s is not None), default=0)
    phase = elapsed / 1.22 % (count + 0.35)
    traces = []
    for text, stage in zip(edges, stages, strict=True):
        left, right, *part = text.split("/")
        if bridge and stage is None:
            continue
        load = bridge and (left, right) == ("M", "e")
        if load and bridge.changed:
            part[0] = "10 kΩ"
        start, end = points[left], points[right]
        if n == 2 and right == "0 V" and mixer != MIXER_READY:
            # Keep the third resistor, with a visible break just above the 0 V return.
            x, y = end
            end = (x, y - 35)
            pg.draw.circle(c.screen, GOLD, end, 6, 2)
            center(c, "Gap", (x + 30, y - 17), 15, GOLD)
        a, b = start, end
        if len(part) > 1:
            row = a[1] + int(part[1]) * 70
            a, b = (a[0], row), (b[0], row)
            if n == 0 and row > start[1]:
                center(c, "[T]", (b[0] + 35, row), 16, GOLD)
                if reef_gap:
                    # U2 stays tied to the LED. Only U1 comes off the left fork.
                    tip = a[0], row - 18
                    pg.draw.lines(c.screen, EDGE, False, [tip, *resistor_path(a, b), end], 3)
                    pg.draw.circle(c.screen, GOLD, tip, 6, 2)
                    center(c, "Gap", (a[0] - 30, row - 42), 15, GOLD)
                    center(c, "1 kΩ   •   0 mA", ((a[0] + b[0]) // 2, row - 26), 16, FOAM)
                    continue
            if n == 1:
                if row > start[1]:
                    center(c, "[T]", (a[0] - 35, row), 16, GOLD)
                    if bypass:
                        idle_branch(c, a, b, end)
                        continue
                _, ma, _ = tide_readings(bypass)
                part[0] += f"   •   {ma:.2f} mA"
        mid = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
        led = part and part[0] == "LED"
        route = [a, b]
        if part and not led:
            route = resistor_path(a, b)
            if a[1] == b[1]:
                center(c, part[0], (mid[0], mid[1] - 26), 16, WHITE)
            else:
                c.text(part[0], mid[0] + 16, mid[1] - 10, 16, SUN if load else WHITE)
                if load:
                    color = MINT if bridge.changed else GOLD
                    center(c, "[T]", (mid[0] - 30, mid[1]), 16, color)
                    rect = pg.Rect(mid[0] - 52, mid[1] - 30, 129, 60)
                    c.targets.append((rect, bridge.toggle))
                    if rect.collidepoint(pg.mouse.get_pos()):
                        pg.draw.rect(c.screen, color, rect, 2)
        path = [start, *route, end]
        pg.draw.lines(c.screen, FOAM if stage is not None else EDGE, False, path, 3)
        if led:
            x, y = mid
            arrived = c.reduced_motion or phase >= stage + 0.5
            if arrived:
                c.screen.blit(spark(YELLOW), (x - 19, y - 19))
            pg.draw.polygon(
                c.screen, "#ff886b" if arrived else "#ae514d", [(x - 14, y - 15), (x - 14, y + 15), (x + 13, y)]
            )
            pg.draw.line(c.screen, FOAM, (x + 14, y - 15), (x + 14, y + 15), 3)
            center(c, "A   LED   K", (x, y - 31), 15, SUN)
        if stage is not None:
            still = (route[-2], b) if len(route) > 2 else (a, b)
            if led:
                still = ((mid[0] + 18, mid[1]), b)
            spans = ((2, len(path) - 3),) if part and not led else ()
            traces.append((still if c.reduced_motion else path, phase - stage, spans))
    for name, (x, y) in points.items():
        pg.draw.circle(c.screen, SUN, (x, y), 5)
        if not name.islower():
            # Keep the labels clear of the vertical forks at the parallel resistors.
            offset = {(1, "M"): -19, (1, "0 V"): 28, (3, "M"): -20}.get((n, name), 0)
            if name == "W" and mixer == MIXER_FLAT:
                name = "5 V"
            center(c, name, (x + offset, y - 24 if y < 540 else y + 23), 16, SUN)
    for path, progress, spans in traces:
        pulse(c.screen, path, progress, steady=c.reduced_motion, resistors=spans)
    instant = elapsed if preview.phase is None else preview.phase
    if n == 0:
        x, y = points["a"]
        motion.jumper(c, "reef wire", reef_gap, ((x, y), (x, y + 52)))
    if n == 1:
        divider_preview(c, points, preview, bypass)
    if n == 2:
        x, y = points["0 V"]
        motion.jumper(c, "mixer ground", mixer != MIXER_READY, ((x, y), (x, y - 35)))
        motion.seat(c, "mixer source", mixer == MIXER_FLAT, (1073, 298, 36, 43))
        mixer_preview(c, instant, mixer, preview.phase)
        return
    if n == 3:
        bridge.draw(c, points, phase)
        return
    caption = (
        "All current takes the 470 Ω path. The shared LED stays on." if reef_gap else
        "About 68% of the current takes the 470 Ω path and 32% takes the 1 kΩ path.",
        "One path to ground gives 1 kΩ. M rises to 1.67 V." if bypass else
        "Two paths to ground give 500 Ω. M stays at 1 V when black moves.",
    )[n]
    center(c, caption, (810, 597), 16, SUN)


def amplifier(c, elapsed, gain_demo):
    """Yellow and purple trace voltages. The ideal inputs draw no load current."""
    gain = 1.5 if gain_demo else 1.0
    phase = elapsed % 6.3
    screen = c.screen
    steady = c.reduced_motion
    center(c, "Input 2.50 V", (572, 181), 16, YELLOW, True)
    center(c, f"Output {2.5 * gain:.2f} V", (808, 181), 16, PURPLE, True)
    center(c, "Output", (1054, 236), 16, FOAM)
    scale_bar(c, (973, 257, 162, 15), motion.pose(c, "gain", gain / 2, .46), PURPLE)
    center(c, "0 V", (983, 290), 14, FOAM)
    center(c, "5 V", (1122, 290), 14, FOAM)

    def draw(path, color, t, *, arrow=None, resistive=False):
        """Overlay a moving pulse on a circuit path, marking any resistor span."""
        pg.draw.lines(screen, color, False, path, 3)
        # A resistor_path ends in a nine-point symbol and a straight lead.
        spans = ((len(path) - 10, len(path) - 2),) if resistive else ()
        pulse(screen, arrow if steady and arrow else path, t, color, steady=steady, resistors=spans)

    # Input divider, sense lead and load return.
    tap = (520, 411)
    draw(resistor_path((520, 285), tap), YELLOW, phase, arrow=((520, 285), (520, 318)), resistive=True)
    draw(resistor_path(tap, (520, 540)), YELLOW, phase - 1, arrow=((520, 504), (520, 540)), resistive=True)
    draw([tap, (734, 411)], YELLOW, phase - 1)
    for y in (348, 476):
        c.text("1 kΩ", 538, y - 10, 16)
    center(c, "+5 V", (520, 263), 16, SUN)
    center(c, "0 V", (520, 562), 16, FOAM)
    pg.draw.line(screen, FOAM, (520, 540), (1094, 540), 3)

    # Feedback is a direct connection in the actual lab. The optional
    # comparison uses a non-inverting 1 + Rf/Rg circuit with the same input.
    output = (942, 377)
    top = (942, 255)
    feedback = (673, 255)
    path = resistor_path(top, feedback) if gain_demo else [top, feedback]
    # Let the input reach the triangle and the gain respond before the
    # output branches toward the load and the feedback network.
    branch = phase - 3.2
    draw([output, *path], PURPLE, branch / 1.8, arrow=(output, top), resistive=gain_demo)
    draw([feedback, (673, 343), (734, 343)], PURPLE, (branch - 1.8) / 0.9, arrow=(feedback, (673, 343)))
    if gain_demo:
        draw(
            resistor_path(feedback, (562, 255)),
            PURPLE,
            (branch - 1.8) / 0.9,
            arrow=((589, 255), (562, 255)),
            resistive=True,
        )
        pg.draw.line(screen, FOAM, (562, 255), (562, 271), 3)
        for j, w in enumerate((12, 8, 4)):
            pg.draw.line(screen, FOAM, (562 - w, 271 + j * 5), (562 + w, 271 + j * 5), 2)
        center(c, "2 kΩ", (618, 232), 16)
        center(c, "1 kΩ", (808, 232), 16)
        pg.draw.circle(screen, PURPLE, feedback, 5)
    else:
        center(c, "Feedback", (808, 232), 16, PURPLE)
    draw([(905, 377), output], PURPLE, (phase - 2.8) / 0.4)
    draw([output, (1094, 377)], PURPLE, branch)
    draw(
        resistor_path((1094, 377), (1094, 540)),
        PURPLE,
        branch - 1,
        arrow=((1094, 488), (1094, 540)),
        resistive=True,
    )
    center(c, "10 kΩ", (1046, 459), 16)
    center(c, "Load", (1046, 483), 15, FOAM)

    triangle = [(734, 292), (734, 462), (905, 377)]
    pg.draw.polygon(screen, SEA, triangle)
    border = FOAM
    if not steady and 2 <= phase < 2.8:
        border = YELLOW if phase < 2.4 else PURPLE
    pg.draw.lines(screen, border, True, triangle, 3)
    for y, sign in ((343, "−"), (411, "+")):
        center(c, sign, (755, y), 22, WHITE)
    center(c, f"{gain:g}×", (801, 377), 20, PURPLE if gain_demo else WHITE, True)
    motion.seat(c, "feedback", gain_demo, (773, 239, 70, 32), PURPLE)
    center(c, "7   +5 V", (844, 305), 16, SUN)
    center(c, "4   −5 V", (844, 448), 16, SUN)
    for y, edge in ((305, 321), (448, 433)):
        pg.draw.line(screen, SUN, (793, y), (793, edge), 3)
        pg.draw.circle(screen, SUN, (793, y), 4)
    for pt, color in (
        (tap, YELLOW),
        ((734, 411), YELLOW),
        ((734, 343), PURPLE),
        (output, PURPLE),
        ((1094, 377), PURPLE),
        ((520, 540), FOAM),
    ):
        pg.draw.circle(screen, color, pt, 5)
    for label, x, y in (("3", 715, 389), ("2", 715, 321), ("6", 962, 355), ("M", 1094, 355)):
        center(c, label, (x, y), 16, WHITE)
    center(c, "Colors trace voltages. The ideal inputs draw no current.", (830, 562), 15, FOAM)
    caption = (
        "Gain demo   •   2.50 V × 1.5 = 3.75 V"
        if gain_demo
        else "Level circuit   •   The follower copies 2.50 V and drives the load."
    )
    center(c, caption, (810, 591), 17, WHITE)


def waiting_scope(g):
    """A first probe can see a source before the pair measures a voltage difference."""
    c = g.c
    source = "W" if "W" in g.pins else "the 5 V rail"
    pair = f"Try {source} and the 0 V rail."
    if g.circuit.short:
        first, second = "Supply shorted", "Choose Check circuit."
    elif g.tips is None:
        first, second = "Waiting for a signal", "Connect the meter at M."
    elif not g.tips:
        first, second = "Red first, then black", pair
    elif len(g.tips) == 1:
        red = tip_to_ground(g.circuit, g.tips[0])
        if red is None:
            first, second = "Red probe   •   OPEN", f"Clear tips and try {source}."
        else:
            first = f"Red to ground   {sample(red, g.now):.2f} V"
            second = "Place black to see the trace."
    elif len(g.open_tips) == 1:
        index = g.open_tips[0]
        name = ("red", "black")[index]
        destination = source if g.hand_leads[1 - index] == (0, 0) else "the 0 V rail"
        first = f"{name.title()}   •   OPEN"
        if g.moving_tip == index:
            second = f"Put {name} on {destination}."
        else:
            second = f"Move {name}, then {destination}."
    else:
        first, second = "Both   •   OPEN", pair
    center(c, first, (1101, 317), 17, GOLD if g.circuit.short or "OPEN" in first else MINT)
    center(c, second, (1101, 346), 15, FOAM)


def compare_signals(g):
    """Hold a fixed vertical scale so a smaller output really looks smaller after a repair."""
    c, t = g.c, wave_time(g)
    for value in (5, 2, 0, -2):
        y = 351 - 12 * value
        c.text(f"{value} V", 969, y - 8, 13, FOAM)
        pg.draw.line(c.screen, EDGE, (1027, y), (1235, y))
    for x in range(1027, 1236, 52):
        pg.draw.line(c.screen, EDGE, (x, 291), (x, 375))
    x = round(1027 + 52 * t)
    pg.draw.line(c.screen, FOAM, (x, 286), (x, 379))
    for signal, color, name, left in ((W_SIGNAL, SUN, "W", 1009), (g.reading, MINT, "M", 1131)):
        c.text(f"{name}   {sample(signal, t):.2f} V", left + 12, 253, 15, color)
        points = [(1027 + i, round(351 - 12 * volts(signal, i / 52))) for i in range(209)]
        pg.draw.lines(c.screen, color, False, points, 4 if name == "W" else 2)
        for cx, cy in ((left, 262), (x, round(351 - 12 * volts(signal, t)))):
            if name == "W":
                pg.draw.rect(c.screen, color, (cx - 5, cy - 5, 11, 11), 2)
            else:
                pg.draw.circle(c.screen, INK, (cx, cy), 5)
                pg.draw.circle(c.screen, color, (cx, cy), 3)
    point = (x, round(351 - 12 * volts(g.reading, t)))
    motion.sample_ring(c, "mixer output", g.probe_index, point, MINT)


def draw_scope(g):
    """One cycle of the measured signal with a live or held sampling dot."""
    c = g.c
    free = g.tips is not None
    reading = g.manual_reading if free else g.reading
    view = g.probes[g.probe_index]
    phase = int(g.now * 4) % 8 if not g.circuit.error and (free or view.phase is None) else 0
    c.screen.blit(radio(not g.circuit.error, phase), (955, 250))
    c.box((955, 277, 292, 108), DEEP, EDGE)
    if g.comparing_wave:
        compare_signals(g)
        return
    if not free and view.phase is not None and g.meter_keys_available:
        label = "Midpoint [V]" if c.reduced_motion else "Live [V]"
        c.button(SCOPE_LIVE, label, g.resume_wave, TILE, MINT)
    else:
        c.text("Scope · " + ("tips" if free else "M"), 993, 253, 15, MINT)
    if reading is None:
        waiting_scope(g)
        return
    mid, swing = reading
    low, high = mid - abs(swing), mid + abs(swing)
    size = max(0.5, abs(swing))

    def trace_point(t):
        """Project the voltage onto the small waveform display around its midpoint."""
        return round(1027 + 52 * t), round(331 - 39 * (volts(reading, t) - mid) / size)

    for i in range(5):
        x = 1027 + 52 * i
        pg.draw.line(c.screen, EDGE, (x, 292), (x, 370))
    for y in (292, 331, 370):
        pg.draw.line(c.screen, EDGE, (1027, y), (1235, y))
    for value, y in ((mid + size, 292), (mid - size, 370)):
        c.text(f"{value:.2f} V", 962, y - 8, 13, FOAM)
    pg.draw.lines(c.screen, MINT, False, [trace_point(i / 52) for i in range(209)], 3)
    held = trace_point(wave_time(g))
    pg.draw.circle(c.screen, SUN, held, 6)
    if not free and not g.circuit.error:
        motion.sample_ring(c, "mixer output", g.probe_index, held, MINT)
        for index, (name, row) in enumerate((("Crest", 303), ("Trough", 341)), 1):
            point = trace_point(g.probes[index].phase)
            ink = FOAM
            if index <= g.measured:
                x, y = point
                pg.draw.lines(c.screen, MINT, False, ((x + 9, y), (x + 12, y + 3), (x + 19, y - 5)), 3)
                ink = MINT
            elif index == g.next_probe_index:
                pg.draw.circle(c.screen, SUN, point, 11, 3)
                ink = SUN
            label = pg.Rect(958, row - 2, 66, 22)
            if label.collidepoint(g.pointer):
                c.box(label, TILE, ink)
            # The small LCD font has no arrow glyphs.
            stem = row + 8
            sign = -1 if index == 1 else 1
            c.box((965, stem - 5, 2, 11), ink)
            for step in range(5):
                c.box((961 + step, stem + sign * step, 10 - 2 * step, 1), ink)
            c.text(name, 974, row, 14, ink)
            hit = pg.Rect(0, 0, 36, 34)
            hit.center = point
            pick = partial(g.scope_sample, index)
            c.targets.extend(((hit, pick), (label, pick)))
    caption = f"{high - low:.2f} V peak to peak"
    if pg.Rect(1027, 280, 209, 103).collidepoint(g.pointer):
        # The cursor inspects the waveform without changing the held sample.
        instant = (g.pointer[0] - 1027) / 52
        x, y = trace_point(instant)
        pg.draw.line(c.screen, FOAM, (x, 288), (x, 374))
        pg.draw.circle(c.screen, WHITE, (x, y), 4)
        caption = f"Cursor   {round(volts(reading, instant), 2) or 0:.2f} V"
    center(c, caption, (1163, 262), 14, WHITE)


def probe_target(g, pos, probe, tint, *, terminal=False):
    """Pair a real point on the drawing with the same selection as its keycap."""
    x, y = pos
    area = pg.Rect(x - 22, y - 40, 60, 70) if terminal else pg.Rect(x - 20, y - 20, 40, 40)
    g.c.targets.append((area, partial(setattr, g, "lesson_probe", probe)))
    hover = area.collidepoint(g.pointer)
    radius = 10 if hover else 7
    pg.draw.circle(g.c.screen, WHITE if hover else tint, pos, radius, 2)


def drawing_controls(g):
    """The player can try a change on the component instead of finding its key."""
    c = g.c
    if g.number == 22:
        for x, probe in zip((1091, 515), g.probes, strict=True):
            probe_target(g, (x, 403), probe, GOLD, terminal=True)
    elif g.number == 23:
        for left, reading, tint in ((523, W_SIGNAL, SUN), (934, mixer_output(g.mixer_stage), MINT)):
            if reading[1]:
                for probe in g.probes[1:]:
                    x = left + 45 * probe.phase
                    y = 495 - round(16 * volts(reading, probe.phase))
                    probe_target(g, (x, y), probe, tint)
    elif g.number == 24:
        c.targets.append((BRIDGE_CENTER, g.bridge_example.cycle))
        if BRIDGE_CENTER.collidepoint(g.pointer):
            motion.corners(c, BRIDGE_CENTER, GOLD)
    elif g.number == 25:
        c.targets.append((AMPLIFIER, partial(compare_gain, g)))
        if AMPLIFIER.collidepoint(g.pointer):
            motion.corners(c, (767, 361, 69, 32), PURPLE)


def draw_lab(g):
    """Present the current lab's illustration, controls and measurement goal."""
    c = g.c
    n = g.number - FIRST_LAB

    c.board_buttons = True
    lesson_frame(c, (68, 43, 1144, 700), PIER)
    board_text.show(c, (102, 77, 255, 29), f"PIER BONUS LEVEL {n + 1}", MINT, 21)
    c.text(g.level.title, 379, 80, 23, SUN)
    if g.can_repair:
        c.button(REPAIR, "Repair board [R]", g.start_repair, MINT, INK, picture="tools")
        c.button(TO_BOARD, "Start empty [Enter]", g.back)
    else:
        c.button(TO_BOARD, "To board [Enter]", g.back, MINT, INK, picture="back")
    dock_view(c, PIER, (102, 147, 323, 131), g.now)
    shark(c, 263, 266, 148, g.now)
    c.text(GUIDE.upper(), 102, 296, 16, SUN, True)
    dialogue, note = g.level.dialogue, NOTES[n]
    if n == 0 and g.reef_gap:
        dialogue = "The pearl still glows. One gold light beside it means only one path is carrying current."
        note = "Follow the gap to the 1 kΩ resistor. Reconnect it to give current a second path."
    if n == 2:
        if g.mixer_stage == MIXER_FLAT:
            dialogue = ("The right resistor goes to 5 V instead of W. With no path to ground, "
                        "both ends of each resistor sit at 5 V.")
            note = ("W still makes a wave, but M stays flat. Choose No ground to reconnect W. "
                    "Only the drawing changes.")
        elif g.mixer_stage == MIXER_OPEN:
            dialogue = ("Now W reaches M. Yellow follows current. With the bottom wire missing, "
                        "only two sources share the mix.")
            note = ("M swings by half as much as W. Choose Working mix to connect the third resistor "
                    "to ground and see the wave shrink.")
    if n == 1 and g.tide_bypass:
        dialogue = "Follow the orange wire. Both ends of the lower resistor are at 0 V. No current goes through it."
        note = ("Just one path leads from M to ground. M now gets a third of the 5 V. "
                "Choose Fix wire to reconnect the second path.")
    if n == 3:
        dialogue = "A scale senses bending as a change in resistance. Add cargo and watch the meter."
    if g.gain_demo:
        dialogue = "Gain tells us how much the voltage grows. Two resistors now feed part of the purple output back to pin 2. The yellow input stays at 2.50 V."
        note = "The gain is 1 + 1 kΩ / 2 kΩ, or 1.5. That makes the output 3.75 V. The power supplies provide the extra energy."
    y = wrap(c, dialogue, (102, 326, 323, 122), 17, WHITE, 3)
    y = wrap(c, note, (102, y + 10, 323, 100), 16, FOAM, 3)
    if g.gain_demo:
        wrap(
            c,
            "This is a comparison only. The board still uses the 1× follower.",
            (102, y + 10, 323, 66),
            16,
            MINT,
            2,
        )
    elif g.can_repair:
        wrap(
            c,
            "Try a repair to find mistakes in a wired board, or start with empty holes.",
            (102, y + 10, 323, 66),
            16,
            MINT,
            2,
        )
    if n == 3:
        g.bridge_example.draw_weight(c)
    c.box((450, 147, 720, 474), DEEP, EDGE)
    elapsed = 0 if c.reduced_motion else g.now - g.lab_started
    if n == 4:
        amplifier(c, elapsed, g.gain_demo)
        c.button(
            GAIN,
            "Show level circuit [G]" if g.gain_demo else "Try 1.5× gain [G]",
            partial(compare_gain, g),
            PURPLE,
            INK,
        )
    else:
        if n == 3:
            g.bridge_example.controls(c)
        elif n == 2:
            for j, name in enumerate(("Flat signal", "No ground", "Working mix")):
                colors = (MINT, INK) if g.mixer_stage == j else (TILE, WHITE)
                c.button(MIXER_CASES[j], f"{name}   [{j + 1}]", partial(setattr, g, "mixer_stage", j), *colors)
        else:
            center(c, "Yellow follows current. Zigzags are resistors.", (810, 186), 17, YELLOW)
        if n in (1, 2):
            # These held samples belong to the drawing, never the scored board meter.
            labels = (
                ("Black on 0 V", "Black on +5 V")
                if n == 1
                else ("Midpoint" if c.reduced_motion else "Live wave", "Hold crest [Up]", "Hold trough [Down]")
            )
            for i, (label, view) in enumerate(zip(labels, g.probes, strict=True)):
                active = g.lesson_probe == view
                c.button(
                    PROBE_KEYS[g.number][i],
                    label + (" [V]" if not active and (n == 1 or i == 0) else ""),
                    lambda t=view: setattr(g, "lesson_probe", t),
                    MINT if active else TILE,
                    INK if active else WHITE,
                )
        if n == 0:
            reef_controls(g)
        if n == 1:
            title = "Fix wire [T]" if g.tide_bypass else "Try fault [T]"
            c.button(TIDE_WIRE, title, g.toggle_tide_wire, GOLD, INK)
            c.targets.append((TIDE_BRANCH, g.toggle_tide_wire))
            if TIDE_BRANCH.collidepoint(g.pointer):
                # Corner ticks stay clear of both meter tips and cannot be mistaken for a wire.
                for x, dx in ((887, 9), (1104, -9)):
                    for y, dy in ((432, 9), (510, -9)):
                        pg.draw.lines(c.screen, GOLD, False, ((x + dx, y), (x, y), (x, y + dy)), 2)
        diagram(c, n, elapsed, g.lesson_probe, g.bridge_example, bypass=g.tide_bypass,
                mixer=g.mixer_stage, reef_gap=g.reef_gap)
    drawing_controls(g)
    goal = g.level.goal
    if g.gain_demo:
        goal = "Compare the two voltages. Choose Show level circuit to see the wiring for Echo Station."
    wrap(c, goal, (103, 649, 1050, 72), 19, WHITE)
    if n == 2:
        practice = ("Choose Start empty to build your own mixer." if g.can_repair
                    else "Choose To board to record a peak on your circuit.")
        c.text("Practice here. " + practice, 103, 686, 23, MINT)
