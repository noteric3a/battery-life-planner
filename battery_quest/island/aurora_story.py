"""The sky ferry, the two landing lights and their clock sequence in the Atoll story."""

from functools import cache
from math import cos, pi, sin

import pygame as pg

from battery_quest.island.aurora import flight_icon
from battery_quest.island.aurora_levels import ORBIT
from battery_quest.island.fixtures import capture_frame, draw_fixture
from battery_quest.island.island_art import center
from battery_quest.island.island_parts import ordered_lamps


INK, NAVY, BLUE = "#100f30", "#243667", "#3073ad"
SKY, ICE, WHITE = "#45ccea", "#a7f5f4", "#fffbe7"
ROSE, RED, PEACH = "#ac264d", "#fc5552", "#ffac69"
SUN, AMBER, MINT = "#fff481", "#ffad30", "#7dffc7"
# Start with both beacons dark, then light the rocket, both ships and finally the shuttle.
CUES = (0, .9, 1.8, 2.7)
TOUCHDOWN = 3.55


def arrival_step(age, still=False):
    """Hold the final signal after touchdown. Never generate a real clock edge."""
    return len(ORBIT) - 1 if still else sum(age >= t for t in CUES[1:])


@cache
def sky_ferry(frame):
    """Draw the ferry at native pixel pitch. Frame zero has planted feet and quiet engines."""
    s = pg.Surface((82, 46), pg.SRCALPHA)

    def r(ink, x, y, w, h):
        s.fill(ink, (x, y, w, h))

    def panel(x, y, w, h, ink):
        r(INK, x - 1, y, w + 2, h)
        r(INK, x, y - 1, w, h + 2)
        r(ink, x, y, w, h)

    # Two lift fans, folding skids and the last blue sparks under each thruster.
    for x in (21, 59):
        if frame:
            length = (4, 7, 5, 6)[frame - 1]
            for w, depth, ink in ((5, length, BLUE), (3, length - 1, SKY), (1, length - 2, WHITE)):
                pg.draw.polygon(s, ink, ((x - w, 36), (x + w, 36), (x, 37 + depth)))
            r(ICE, x + 4 - frame * 2, 41 + frame, 2, 1)
        else:
            panel(x - 2, 35, 4, 4, BLUE)
            panel(x - 6, 38, 12, 2, NAVY)
            r(ICE, x - 4, 38, 6, 1)
        panel(x - 6, 32, 12, 4, BLUE)
        r(NAVY, x - 6, 34, 12, 2)
        r(ICE if frame else NAVY, x - 4, 36, 8, 1)

    # Red triangular pennant, radio mast and two steam funnels.
    r(INK, 35, 2, 2, 13)
    r(WHITE, 35, 3, 1, 9)
    pg.draw.polygon(s, INK, ((20, 6), (34, 1), (34, 10)))
    pg.draw.polygon(s, RED, ((22, 6), (33, 3), (33, 8)))
    r(SUN, 30, 5, 3, 2)
    pg.draw.circle(s, INK, (36, 2), 2)
    r(SUN, 35, 1, 2, 2)
    for x, y in ((11, 12), (21, 9)):
        panel(x, y, 6, 14, ROSE)
        r(RED, x + 1, y + 2, 4, 10)
        r(WHITE, x, y + 4, 6, 3)
        panel(x - 1, y, 8, 2, NAVY)
        r(SKY, x, y, 4, 1)

    # Two decks, a sloped windshield, portholes and a little pilot in the wheelhouse.
    panel(6, 20, 61, 9, ICE)
    panel(29, 12, 32, 12, WHITE)
    pg.draw.polygon(s, INK, ((60, 12), (68, 21), (68, 24), (60, 24)))
    pg.draw.polygon(s, WHITE, ((60, 14), (66, 21), (60, 21)))
    panel(27, 10, 36, 3, ROSE)
    r(RED, 27, 10, 36, 2)
    r(PEACH, 29, 10, 23, 1)
    for x in (31, 38, 45):
        panel(x, 16, 4, 4, BLUE)
        r(SKY, x, 17, 3, 3)
        r(WHITE, x, 16, 2, 1)
    panel(53, 15, 7, 6, BLUE)
    r(INK, 54, 16, 5, 6)
    r(WHITE, 55, 18, 4, 3)
    r(INK, 57, 18, 1, 1)
    r(AMBER, 59, 19, 2, 1)
    panel(5, 23, 65, 6, WHITE)
    for x in range(9, 67, 7):
        r(NAVY, x, 24, 5, 4)
        r(AMBER, x + 1, 25, 3, 3)
        r(SUN, x + 1, 25, 2, 2)

    # Rounded icebreaker bow with a gold rubbing strip and a life ring.
    pg.draw.polygon(s, INK, ((2, 26), (69, 26), (70, 22), (81, 22), (74, 33), (64, 37), (14, 37), (4, 33)))
    pg.draw.polygon(s, ROSE, ((4, 28), (71, 28), (72, 24), (78, 24), (72, 32), (62, 35), (15, 35), (6, 32)))
    r(RED, 6, 28, 66, 4)
    r(AMBER, 6, 28, 66, 1)
    r(PEACH, 12, 31, 21, 1)
    r(WHITE, 70, 26, 6, 2)
    r(SUN, 72, 24, 5, 2)
    for radius, ink in ((5, INK), (4, WHITE), (2, NAVY)):
        pg.draw.circle(s, ink, (40, 30), radius)
    for x in (37, 42):
        for y in (27, 32):
            r(RED, x, y, 2, 2)
    return s


@cache
def platform():
    """An elevated ice dock with a clear space for the four signals between the lamps."""
    s = pg.Surface((120, 92), pg.SRCALPHA)
    for x in (30, 82):
        s.fill(INK, (x, 9, 8, 83))
        s.fill(NAVY, (x + 1, 9, 5, 83))
        s.fill(BLUE, (x + 2, 9, 1, 83))
        for y in range(16, 92, 10):
            s.fill(INK, (x - 1, y, 10, 3))
            s.fill(BLUE, (x, y, 8, 1))
    for y in range(12, 92, 25):
        for a, b in ((36, 83), (83, 36)):
            pg.draw.line(s, INK, (a, y), (b, y + 24), 4)
            pg.draw.line(s, NAVY, (a, y), (b, y + 24), 2)
    for x, other in ((11, 30), (108, 89)):
        pg.draw.line(s, INK, (x, 10), (other, 29), 4)
        pg.draw.line(s, BLUE, (x, 10), (other, 29), 2)
    s.fill(INK, (1, 0, 118, 15))
    s.fill(NAVY, (3, 2, 114, 12))
    s.fill(BLUE, (3, 12, 114, 1))
    s.fill(ICE, (2, 0, 116, 2))
    s.fill(WHITE, (4, 0, 112, 1))
    for x in (6, 23, 94, 111):
        s.fill(INK, (x, 4, 3, 7))
        s.fill(AMBER, (x, 4, 2, 5))
        s.fill(SUN, (x, 4, 2, 2))
    s.fill(INK, (31, 3, 58, 9))
    return pg.transform.scale_by(s, 4)


def sequence(c, step):
    """Leave all four pairs visible, including when motion is off."""
    for j, pair in enumerate(ORBIT):
        x = 942 + 52 * j
        ink = SUN if j == step else ICE
        center(c, pair, (x, 280), 16, ink, True)
        if j == step:
            c.box((x - 17, 293, 34, 3), ink)
        if j < 3:
            pg.draw.polygon(c.screen, BLUE, ((x + 24, 276), (x + 29, 281), (x + 24, 286)))


def approach(age):
    """Cross above the dialogue, brake over the gantry, then settle onto the skids."""
    u = min(1, max(0, age / 2.65))
    v = min(1, max(0, (age - 2.55) / (TOUCHDOWN - 2.55)))
    x = 1020 - round(1110 * (1 - u) ** 1.55)
    # Finish growing on descent to clear the lights and the upper controls.
    descent = v * v * (3 - 2 * v)
    scale = 2 + .5 * (max(0, (x - 730) / 290) + descent)
    y = 174 - round(14 * min(1, max(0, (x - 560) / 230))) + round(92 * descent)
    return x, y, scale


def draw_ferry(c, x, y, scale, age, *, landed=False, deck=None):
    frame = 0 if landed else 1 + int(age * 10) % 4
    sprite = pg.transform.scale_by(sky_ferry(frame), scale)
    rect = sprite.get_rect(centerx=x, top=y - round(41 * scale))
    if deck is not None:
        rect.height = min(rect.height, deck - rect.top)
    c.screen.blit(sprite, rect, (0, 0, *rect.size))


def homecoming(c, age):
    x, y, scale = approach(age)
    if x > 890:
        w = 114 + round(85 * (y - 160) / 92)
        pg.draw.ellipse(c.screen, BLUE, (1020 - w // 2, 248, w, 8))
    draw_ferry(c, x, y, scale, age, landed=age >= TOUCHDOWN, deck=252)
    # Two puffs dissipate as the engines cut out.
    if 0 <= age - TOUCHDOWN < .55:
        u = (age - TOUCHDOWN) / .55
        for side in (-1, 1):
            for j in range(4):
                px = 1020 + side * (67 + j * 10 + round(29 * u))
                py = 248 - round((17 + 4 * (j % 2)) * u)
                pg.draw.circle(c.screen, ICE if j % 2 else WHITE, (px, py), round(8 * (1 - u)))


@cache
def sky_icon(module, lit, frame, scale):
    """Lift the level's artwork off its metal leads for the story."""
    image = pg.Surface((54, 18), pg.SRCALPHA)
    draw_fixture(image, module.fixture, lit, module.profile.art == "green_led", frame, mounted=False)
    return pg.transform.scale_by(image.subsurface((14, 0, 27, 18)), scale)


def draw_signal(c, module, point, lit, age, scale):
    """Use exactly the lamp from this mission. Only a new 1 gets a moving highlight."""
    frame = capture_frame(age) if lit and not c.reduced_motion else 0
    image = sky_icon(module, lit, frame, scale)
    c.screen.blit(image, image.get_rect(center=point))


def draw_launch(c, lamps, age, *, storm=False, finale=False):
    """Repeat the player's launch sequence on the ice dock without touching their score."""
    step = 0 if storm else arrival_step(age, c.reduced_motion)
    pair = ORBIT[step]
    c.screen.blit(platform(), (780, 252))
    sequence(c, step)
    for j, (x, lamp) in enumerate(zip((844, 1196), lamps, strict=True)):
        lit = pair[j] == "1"
        changed = age - CUES[step] if step and ORBIT[step - 1][j] == "0" else None
        draw_signal(c, lamp, (x, 218), lit, changed, 4)
        center(c, lamp.pins[0], (x, 281), 15, SUN if lit else ICE, True)
    if finale:
        homecoming(c, age)
    elif storm:
        cloud = pg.transform.scale_by(flight_icon("storm", 0), 4)
        c.screen.blit(cloud, cloud.get_rect(center=(1020, 163)))
        for j in range(6):
            x = 958 + j * 22
            y = 210 + (j * 11 + round(age * 70)) % 25
            pg.draw.line(c.screen, SKY, (x, y), (x - 5, y + 10), 3)
    return pair


def draw_orbit(c, lamps, age):
    step = int(age / .9) % 4 if not c.reduced_motion else 2
    pair = ORBIT[step]
    pg.draw.ellipse(c.screen, BLUE, (829, 140, 382, 119), 3)
    planet = pg.transform.scale_by(flight_icon("orbit", step), 5)
    c.screen.blit(planet, planet.get_rect(center=(1020, 196)))
    for j, (x, lamp) in enumerate(zip((845, 1195), lamps, strict=True)):
        y = 170 if pair[j] == "1" else 225
        draw_signal(c, lamp, (x, y), pair[j] == "1", age % .9 if ORBIT[step - 1][j] == "0" else None, 5)
    c.box((901, 262, 238, 39), INK)
    sequence(c, step)
    return pair


def return_lights(c, age):
    """Small, one-shot bursts above the conversation after a safe landing."""
    for j, (x, y, ink) in enumerate(((192, 134, SUN), (716, 92, MINT), (432, 134, PEACH))):
        u = .58 if c.reduced_motion else (age - j * .48) / 1.35
        if not 0 <= u < 1:
            continue
        for k in range(12):
            theta = k * pi / 6 + j * .38
            radius = (31 if k % 2 else 42) * (2 * u - u * u)
            cx = x + 3 * round(radius * cos(theta) / 3)
            cy = y + 3 * round((radius * sin(theta) + 12 * u * u) / 3)
            size = 3 if u > .72 else 6
            c.box((cx - size, cy, 2 * size + 3, 3), ink)
            c.box((cx, cy - size, 3, 2 * size + 3), WHITE)


def distress(c, lamp, age):
    """One call reaches the receiver. Its SOS stays lit after the radio waves stop."""
    draw_ferry(c, 910, 229 + round(3 * sin(age * 2)), 3, age)
    for j in range(3):
        u = (.27 + j * .27) if c.reduced_motion else (age - j * .24) / .86
        if 0 <= u <= 1:
            x = 1000 + round(72 * u)
            pg.draw.lines(c.screen, (MINT, ICE, SUN)[j], False,
                          ((x, 109), (x + 12, 121), (x + 12, 144), (x, 156)), 5)
    draw_signal(c, lamp, (1170, 163), c.reduced_motion or age >= .85, age - .85, 6)


def first_light(c, lamp, age):
    """Show dawn above the ice and a broken reflection under the ferry."""
    y = 232 + round(4 * sin(age * 2))
    draw_ferry(c, 941, y, 3, age)
    for j in range(8):
        offset = 4 * round(sin(2 * age + j) * 2)
        w = (198, 184, 69, 131, 150, 112, 81, 40)[j]
        c.box((941 + offset - w // 2, 249 + 6 * j, w, 4), (ROSE, BLUE, NAVY, BLUE)[j % 4])
    draw_signal(c, lamp, (1165, 200), True, age, 6)


def comet(c, lamp, age):
    """Trace the comet across the sky just above the ferry's pennant."""
    x = 1144 - round(222 * min(age / 3.4, 1))
    y = 116 + round(22 * min(age / 3.4, 1))
    draw_signal(c, lamp, (x, y), True, age, 4)
    draw_ferry(c, 992 + round(50 * sin(age)), 266 + round(6 * sin(2 * age)), 2, age)


def draw_sky(g, page, elapsed, finale):
    """Stage a short demonstration in the space above Six Seven, outside all controls."""
    c = g.c
    lamps = ordered_lamps(g.level)
    age = 0 if c.reduced_motion else elapsed
    if g.number == 50:
        if finale and (page or c.reduced_motion):
            age = TOUCHDOWN + 1
        if finale and page:
            return_lights(c, elapsed)
        return draw_launch(c, lamps, age, storm=not finale and page == 0, finale=finale)
    if g.number == 49:
        return draw_orbit(c, lamps, age)
    scene = {46: comet, 47: first_light, 48: distress}[g.number]
    scene(c, lamps[0], age)
