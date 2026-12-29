"""Signal Island's end-of-level animation. Time is measured from the winning check."""

from functools import cache, partial
from math import ceil, cos, pi, sin, tau

import pygame as pg

from battery_quest.common.console import MINT, RED, SIZE, WHITE, font
from battery_quest.island import six_seven
from battery_quest.island import island_dancer as dancer
from battery_quest.island import island_elephant as elephant
from battery_quest.island.island_art import DEEP, EDGE, FOAM, GUIDE, SUN, center, sprite, star
from battery_quest.island.island_scenery import COVE, LAGOON, foreground, landscape
from battery_quest.meter_bay import rooftop, triple_t

REVEAL = 3.5
SCORE_TIME = 2.1
FIRST_IMPACT, INTERVAL = 0.55, 0.41
STARS = ((452, 186, 92), (640, 142, 112), (828, 186, 92))
INK = "#0a102d"
GOLD = "#ffc644"


def clamp(t):
    """Keep an animation fraction between its start and end values."""
    return min(1, max(0, t))


@cache
def harbor():
    """Build the night harbor on the same 4 px grid as the story scenes."""
    sky = pg.Surface((320, 196))
    for a, b, top, bottom in (
        (0, 112, "#090f29", "#193766"),
        (112, 160, "#193766", "#cb7191"),
        (160, 196, "#28799c", "#092342"),
    ):
        for y in range(a, b):
            sky.fill(pg.Color(top).lerp(bottom, (y - a) / (b - a)), (0, y, 320, 1))
    for i in range(95):
        x, y = 67 * i % 320, i * i * 17 % 121
        sky.fill(("#c8effa", "#6193b3", "#4b709a")[i % 3], (x, y, 1, 1))
    for x, y, w in [
        (4, 87, 40),
        (61, 103, 28),
        (269, 71, 46),
        (298, 99, 32),
        (17, 117, 69),
        (234, 121, 38),
    ]:
        for j in range(3):
            sky.fill("#465882", (x + 5 * j, y - 2 * j, w - 10 * j, 2))
    for i in range(106):
        x, y = i * 73 % 320, 161 + i * 19 % 34
        if not (92 <= x <= 228 and 172 <= y <= 186):
            sky.fill(("#64c8cd", "#2d88aa", "#174769")[i % 3], (x, y, 1 + i % 8, 1))
    # Headlands, the light keeper's island, and its striped tower.
    for x in range(320):
        h = int(8 + 3 * sin(x / 13) + 3 * cos(x / 7) + 4 * sin(x / 24))
        sky.fill("#303662", (x, 160 - h, 1, h))
        h = max(0, int(4 + sin(x / 5) * 3 + 6 * sin(x / 18)))
        sky.fill("#15294d", (x, 160 - h, 1, h))
    for y, x, w in ((151, 266, 30), (154, 260, 45), (157, 257, 54), (160, 252, 65), (163, 249, 71)):
        sky.fill("#0d1d3b", (x, y, w, 4))
        sky.fill("#32536a", (x, y, w, 1))
    for i in range(9):
        sky.fill("#efb184", (279 + i % 3 * 3 - i, 166 + i * 3, 8 + i % 5, 1))
    for y in range(119, 152):
        r = 5 + (y - 119) // 8
        sky.fill(INK, (281 - r, y, 2 * r + 1, 1))
        sky.fill(("#fff1c6", "#e14c53")[(y - 119) // 7 % 2], (282 - r, y, r + 1, 1))
        sky.fill(("#a8a9ba", "#88355d")[(y - 119) // 7 % 2], (283, y, r - 2, 1))
    for y in (124, 138, 147):
        sky.fill(INK, (279, y, 2, 4))
    sky.fill(INK, (274, 106, 15, 14))
    sky.fill("#ffb348", (276, 109, 11, 8))
    sky.fill("#fff4b6", (278, 109, 7, 8))
    sky.fill(INK, (271, 117, 21, 3))
    sky.fill(INK, (281, 97, 1, 8))
    pg.draw.polygon(sky, INK, [(271, 108), (281, 100), (291, 108)])
    pg.draw.polygon(sky, "#e14c53", [(274, 107), (281, 102), (286, 107)])
    sky.fill("#ffdc80", (280, 97, 3, 2))
    # A little pier leaves space for the guide's landing.
    for x in (7, 31, 57, 73):
        sky.fill(INK, (x, 157, 6, 26))
        sky.fill("#763e43", (x + 1, 158, 3, 20))
        sky.fill("#ddb26d", (x, 157, 6, 2))
    sky.fill(INK, (0, 160, 81, 8))
    sky.fill("#874345", (0, 161, 80, 5))
    for x in range(0, 80, 16):
        sky.fill("#ffba69", (x, 160, 15, 2))
        sky.fill("#bb6945", (x, 162, 15, 2))
        sky.fill("#633840", (x + 9, 163, 4, 1))
    return sky


@cache
def stage(guide):
    """Prepare a shaded landing for each guide behind the animated star reveal."""
    if guide == GUIDE:
        return harbor()
    if guide == triple_t.NAME:
        return pg.transform.scale(rooftop.skyline(SIZE), (320, 196))
    from battery_quest.island.island_scenery import AURORA

    place = {elephant.NAME: LAGOON, six_seven.NAME: AURORA}.get(guide, COVE)
    scene = pg.transform.scale(landscape(place), (320, 196))
    scene.fill("#526387", special_flags=pg.BLEND_RGB_MULT)
    scene.blit(foreground(place), (0, 0))
    return scene


def backdrop(c, t, guide):
    """Light the stage behind the stars and sweep the lighthouse beam on the pier."""
    scene = stage(guide).copy()
    glow = pg.Surface(scene.get_size(), pg.SRCALPHA)
    for r in range(139, 0, -4):
        pg.draw.circle(glow, (44, 154, 195, round(137 * (1 - r / 140) ** 2)), (160, 56), r)
    scene.blit(glow, (0, 0))
    glow.fill((0, 0, 0, 0))
    for i in range(16):
        a = i * tau / 16 + t * 0.1
        pg.draw.polygon(
            glow,
            (118, 223, 234, 22),
            [(160, 56)] + [(160 + 210 * cos(b), 56 + 210 * sin(b)) for b in (a, a + 0.165)],
        )
    # Fade the rays into the horizon and sweep a cone of light over the water.
    for y in range(76, 196):
        glow.fill((255, 255, 255, int(255 * clamp((134 - y) / 58))), (0, y, 320, 1), pg.BLEND_RGBA_MULT)
    scene.blit(glow, (0, 0))
    if guide == GUIDE:
        glow.fill((0, 0, 0, 0))
        beam = 98 + int(13 * sin(t * 1.6))
        pg.draw.polygon(glow, (255, 219, 126, 46), [(281, 113), (214, beam - 11), (214, beam + 11)])
        scene.blit(glow, (0, 0))
        for r in range(20, 0, -1):
            pg.draw.circle(glow, (255, 210, 81, round(158 * (1 - r / 20) ** 2)), (281, 113), r)
        scene.blit(glow, (261, 93), (261, 93, 40, 40))
    pg.transform.scale(scene, SIZE, c.screen)


def sparkle(screen, x, y, size, color):
    """Paint a small cross-shaped glint from overlapping pixel rectangles."""
    for a, b in ((1, 4), (2, 2), (4, 1)):
        pg.draw.rect(screen, color, (x - a * size, y - b * size, 2 * a * size, 2 * b * size))


@cache
def trophy(perfect):
    """A silver cup for completing the trails, gilded when every star is earned."""
    light, face, edge, shadow = (
        ("#fffacf", "#ffdc55", "#ff9c28", "#b64920")
        if perfect else ("#edffff", "#a5ebf5", "#58a6cf", "#31619b")
    )
    cup = pg.Surface((20, 20), pg.SRCALPHA)
    for side in (0, 15):
        cup.fill(INK, (side, 3, 5, 6))
        cup.fill(face, (side + 1, 4, 3, 4))
        cup.fill(DEEP, (side + 2, 5, 1, 2))
        cup.fill(edge, (side + 2, 8, 2, 1))
    for y, width in enumerate((12, 14, 14, 12, 12, 12, 12, 12, 10, 10, 8, 6, 4, 4, 6, 10, 12, 12, 14, 14)):
        x = (20 - width) // 2
        cup.fill(INK, (x, y, width, 1))
        if y in (0, 19):
            continue
        cup.fill(shadow, (x + 1, y, width - 2, 1))
        cup.fill(edge if y in (3, 11, 18) else face, (x + 1, y, width - 3, 1))
        if width > 6:
            cup.fill(light, (x + 2, y, width - 5 if y in (1, 15) else 1, 1))
    cup.fill("#144465", (6, 16, 8, 2))
    cup.fill(MINT, (8, 16, 4, 1))
    for y, x, width in ((4, 10, 2), (5, 9, 2), (6, 8, 4), (7, 9, 2), (8, 8, 2), (9, 8, 1)):
        cup.fill(shadow, (x, y, width, 1))
    return pg.transform.scale_by(cup, 4)


def draw_completion(c, scores, next_star, show_stars):
    """Show the combined best, including half stars and the separate Meter Bay save."""
    count = sum(n for _, n, _ in scores)
    earned = sum(score for _, _, score in scores)
    perfect = earned == 3 * count
    c.box((968, 319, 291, 290), DEEP, EDGE)
    c.box((971, 322, 285, 38), "#19395b")
    center(c, f"{count} LEVELS COMPLETE", (1113, 342), 14, MINT, True)
    c.screen.blit(trophy(perfect), (978, 365))
    sparkle(c.screen, 1054, 373, 1, SUN)
    sparkle(c.screen, 989, 419, 1, WHITE)
    center(c, f"{earned:g} / {3 * count}", (1153, 392), 16, SUN, True)
    center(c, "All stars earned!" if perfect else "Stars earned", (1153, 422), 16, WHITE)
    for i, (name, n, score) in enumerate(scores):
        y = 464 + i * 34
        row = pg.Rect(980, y - 16, 267, 34)
        if row.collidepoint(pg.mouse.get_pos()):
            c.box(row, "#19395b", MINT)
        c.targets.append((row, partial(show_stars, i)))
        c.box((984, y - 16, 259, 1), EDGE)
        c.text(f"{name} ({n})", 985, y - 10, 16, WHITE)
        text = font(16).render(f"{score:g} / {n * 3}", True, SUN)
        c.screen.blit(text, text.get_rect(midright=(1197, y)))
        star(c.screen, 1212, y, 10, 1)
        center(c, ">", (1235, y), 16, MINT)
    if next_star:
        label, action = next_star
        c.button((980, 557, 267, 39), label, action)
    else:
        center(c, "Build your own circuits in Sandbox.", (1113, 577), 15, FOAM)


@cache
def medal(fill, lean):
    """Bevel the five arms individually. A half medal clips only its gold face."""
    image = pg.Surface((124, 124), pg.SRCALPHA)

    def points(r):
        """Generate the alternating outer and inner vertices of a five-point star."""
        return [
            (
                62 + round(sin(i * pi / 5 + lean * 0.13) * r * (0.49 if i % 2 else 1)),
                59 - round(cos(i * pi / 5 + lean * 0.13) * r * (0.49 if i % 2 else 1)),
            )
            for i in range(10)
        ]

    pg.draw.polygon(image, INK, [(x, y + 5) for x, y in points(60)])
    pg.draw.polygon(image, INK, points(60))
    for gold in (False, True):
        if gold and not fill:
            break
        if gold:
            image.set_clip((0, 0, round(124 * fill), 124))
        rim, edge, light, shade, face = (
            ("#bc521b", "#fff0a0", "#fffaaf", "#e68516", "#ffcb29")
            if gold
            else ("#182442", "#58738f", "#4a6583", "#263856", "#334867")
        )
        pg.draw.polygon(image, rim, [(x, y + 3) for x, y in points(55)])
        pg.draw.polygon(image, edge, points(55))
        ring = points(51)
        for j, a in enumerate(ring):
            pg.draw.polygon(image, light if j % 2 else shade, [(62, 59), a, ring[(j + 1) % 10]])
        pg.draw.polygon(image, face, points(39))
        if gold:
            pg.draw.polygon(image, "#ffdf4f", [(62, 59), *points(39)[6:], points(39)[0], points(39)[1]])
    image.set_clip(None)
    return image


@cache
def ribbon():
    """A folded pennant with stitched edges and a shadow below the lettering."""
    cloth = pg.Surface((396, 72), pg.SRCALPHA)
    for sign in (-1, 1):

        def fold(color, vertices, sign=sign):
            """Mirror a colored ribbon fold around the center of the banner."""
            pg.draw.polygon(cloth, color, [(198 + sign * x, y) for x, y in vertices])

        fold(INK, [(126, 16), (197, 16), (180, 43), (197, 71), (125, 71)])
        fold("#952540", [(128, 19), (192, 19), (176, 43), (192, 67), (128, 67)])
        fold("#ea4649", [(130, 20), (190, 20), (175, 42), (130, 48)])
        fold("#ffad58", [(152, 20), (191, 20), (189, 23), (152, 23)])
        fold("#521b3a", [(126, 67), (152, 54), (126, 42)])
    for color, rect in (
        (INK, (43, 1, 310, 57)),
        ("#9e2642", (46, 4, 304, 51)),
        ("#f54d47", (46, 4, 304, 43)),
        ("#da343e", (46, 35, 304, 15)),
        ("#ffb752", (46, 5, 304, 2)),
        ("#ff9b45", (46, 48, 304, 2)),
    ):
        cloth.fill(color, rect)
    for x in (59, 337):
        sparkle(cloth, x, 27, 1, "#ffda6f")
    banner = pg.transform.scale_by(cloth, 2)
    for y, col in ((63, "#79223b"), (59, "#b83230"), (55, "#fff6cf")):
        text = font(48, True).render("VICTORY!", False, col)
        banner.blit(text, text.get_rect(center=(396, y)))
    return banner


def burst(screen, x, y, age):
    """Scatter short-lived sparkles around a star as it lands."""
    if not 0 <= age < 0.55:
        return
    progress = age / 0.55
    for i in range(14):
        a = tau * i / 14
        distance = 48 + (1 - (1 - progress) ** 2) * (68 + i % 3 * 14)
        px = x + round(cos(a) * distance)
        py = y + round(sin(a) * distance + 42 * progress**2)
        sparkle(screen, px, py, max(1, round(3 * (1 - progress))), (SUN, WHITE, GOLD)[i % 3])


def draw_medal(screen, image, x, y, size):
    """Scale a medal around its center so it stays anchored during the reveal."""
    scaled = pg.transform.scale(image, (size, size))
    screen.blit(scaled, scaled.get_rect(center=(x, y)))


def awards(c, rating, t):
    """Time the landing and glint of each star according to the earned score."""
    for i, (x, y, r) in enumerate(STARS):
        age = t - (FIRST_IMPACT + i * INTERVAL)
        fraction = clamp(rating - i)
        draw_medal(c.screen, medal(0, i - 1), x, y, 2 * r)
        if not fraction or age < -0.29:
            continue
        if age < 0:
            flight = (-age / 0.29) ** 2
            scale = 1 + flight * 0.72
            offset = -round(flight * 315)
        else:
            scale = 1 - 0.15 * sin(age * 26) * max(0, 1 - age / 0.32) ** 2
            offset = 0
        draw_medal(c.screen, medal(fraction, i - 1), x, y + offset, round(2 * r * scale))
        burst(c.screen, x, y, age)
        if age >= 0.2:
            sparkle(c.screen, x - r // 3, y - r // 4, round(2 + sin(5 * age)), WHITE)


@cache
def mascot(jumping):
    """Turn the shark's standing or jumping pose toward the victory display."""
    return pg.transform.flip(sprite(250, jumping), True, False)


def celebration(c, t, count, guide):
    """Synchronize the guide's jumps and confetti with the star landings."""
    # The guide lands on each impact, including a partial star.
    phase = 1 + (t - FIRST_IMPACT) / INTERVAL
    lift = 0
    if 0 < phase < count:
        lift = round(49 * 4 * (phase % 1) * (1 - phase % 1))
    if guide != GUIDE:
        artist = {dancer.NAME: dancer, elephant.NAME: elephant, triple_t.NAME: triple_t, six_seven.NAME: six_seven}[guide]
        artist.celebrate(c, lift)
    else:
        pg.draw.ellipse(c.screen, "#40243a", (63 + lift // 2, 631, 193 - lift, 14))
        image = mascot(lift > 8)
        c.screen.blit(image, image.get_rect(midbottom=(161, 640 - lift)))
    for i in range(96):
        age = t - 0.48 - (i % 27) * 0.047
        if not 0 < age < 2.05 or t >= REVEAL:
            continue
        x = (i * 79) % 1280 + round(26 * sin(i + age * 6))
        y = round(410 * age - 45)
        if 310 < x < 970 and y > 220:
            continue
        w = round(4 * cos(i + age * 11))
        pg.draw.line(c.screen, (MINT, SUN, "#ff7966", FOAM)[i % 4], (x, y), (x + w, y + 7), 4)


def plaque(c, title, rating, count, hints, note, count_label="WIRES", *, headline="Level 1 unlocked!"):
    """Frame the completed level's results and explain the player's score."""
    for rect, color in [
        ((327, 409, 626, 163), INK),
        ((330, 412, 620, 153), "#497ba0"),
        ((333, 415, 614, 147), "#10274a"),
        ((333, 415, 614, 38), "#19395b"),
    ]:
        c.box(rect, color)
    for x in (346, 934):
        for y in (432, 547):
            c.box((x - 3, y - 3, 6, 6), GOLD)
    size = 18 if rating is None else 19
    while size > 15 and font(size, True).size(title)[0] > 562:
        size -= 1
    center(c, title, (640, 434), size, WHITE, True)
    if rating is None:
        center(c, headline, (640, 491), 24, MINT, True)
    else:
        for x in (545, 735):
            c.box((x, 468, 2, 48), "#315775")
        for x, label, n in (
            (450, "STARS", f"{rating:g} / 3"),
            (640, count_label, count),
            (830, "HINTS", hints),
        ):
            center(c, label, (x, 475), 14, FOAM)
            center(c, n, (x, 505), 21, SUN if x == 450 else WHITE, True)
    center(c, note, (640, 543), 17 if font(17).size(note)[0] <= 562 else 15, MINT)


def score_visible(g):
    """Enable the onward shortcut when the score replaces the skip prompt."""
    return g.c.reduced_motion or g.time - g.win_started >= SCORE_TIME


def draw_victory(g, name, note, *, readings=None, guide=GUIDE, passed_tests=None):
    """Stage the results reveal or show the final frame immediately in reduced motion."""
    c = g.c
    t = REVEAL if c.reduced_motion else g.time - g.win_started
    backdrop(c, t, guide)
    count = ceil(g.rating) if g.number and passed_tests is None else 1
    celebration(c, t, count, guide)
    if passed_tests is None and g.number:
        awards(c, g.rating, t)
    elif passed_tests is None:
        # The tutorial unlocks the pier without adding any stars to the map.
        y = 152 - round(300 * (1 - clamp(t / FIRST_IMPACT)) ** 2)
        for radius, color in ((106, INK), (99, GOLD), (89, "#ac521c"), (83, "#0e5863")):
            pg.draw.circle(c.screen, color, (640, y), radius)
        for dy, color in ((6, DEEP), (0, MINT)):
            pg.draw.lines(
                c.screen, color, False, [(590, y + dy), (625, y + 33 + dy), (690, y - 35 + dy)], 21
            )
        burst(c.screen, 640, 152, t - FIRST_IMPACT)
    banner = ribbon()
    if t < 0.43:
        # Stretch out from the knot, overshoot once, then settle above the score.
        p = clamp(t / 0.43)
        banner = pg.transform.scale_by(banner, 1 - 0.68 * (1 - p) ** 3 + 0.1 * sin(pi * p))
    c.screen.blit(banner, banner.get_rect(center=(640, 317)))
    count = passed_tests if passed_tests is not None else len(g.wires) if readings is None else readings
    plaque(
        c,
        name,
        g.rating if g.number and passed_tests is None else None,
        count,
        g.hints,
        note,
        "TESTS PASSED" if passed_tests is not None else "WIRES" if readings is None else "READINGS",
        headline=f"{passed_tests} of {len(g.level.table)} tests passed" if passed_tests is not None else "Level 1 unlocked!",
    )
    if g.save_error:
        c.box((327, 691, 626, 52), INK)
        center(c, g.save_error, (556, 717), 16, RED)
    else:
        if not score_visible(g):
            caption = "Click outside the buttons or press Space to skip"
        elif passed_tests is not None:
            caption = "Challenge complete"
        elif g.number:
            best = g.best.get(g.number)
            if best is None:
                caption = f"This run   {g.rating:g} / 3 stars"
            elif best > g.rating:
                caption = f"This run   {g.rating:g} / 3     ·     Best kept   {best:g} / 3"
            else:
                caption = f"Best on map   {best:g} / 3 stars"
        else:
            caption = "Tutorial complete."
        width = font(16).size(caption)[0] + 44
        c.box((640 - width // 2, 698, width, 38), DEEP, EDGE)
        center(c, caption, (640, 717), 16, WHITE)
        if t < SCORE_TIME:
            c.box((641 - width // 2, 732, int((width - 2) * clamp(t / SCORE_TIME)), 3), GOLD)
