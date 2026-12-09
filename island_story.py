"""Short, replayable dock scenes. Story time never advances a circuit or spends a star."""

from functools import cache
from math import cos, pi, sin

import pygame as pg

import island_dancer as dancer
from console import INK, MINT, SIZE, WHITE
from island_art import ASSETS, DEEP, GUIDE, SUN, center, sprite, wrap
from island_labs import FIRST_LAB

SCENES = (
    (
        f"Hey! I'm {GUIDE}. Three shoes, two fins, and one very dark lighthouse.",
        "Last night's storm knocked out every light from here to the reef. Our ferry needs a way home.",
        "Let's build a dock light. I'll show you how to pick parts from the library, place them and fix mistakes as we go.",
    ),
    (
        "I can see my sneakers again! Now the crew at the far end of the pier needs a green light.",
        "This time you choose the route. Keep the resistor in the same path as the LED.",
    ),
    (
        "The new lamp needs a little more protection. I've got two small resistors in my pocket. Can we use both?",
    ),
    (
        "The bridge keeper needs a way to stop boats. A switch lets us break the path without pulling out wires.",
    ),
    ("See those rocks? We need a light on each side. If a gull knocks out one, the other has to stay on.",),
    (
        "The tide gauge expects half the voltage on our rail. Too high and it'll tell me I'm underwater. Again.",
    ),
    (
        "Last job on the pier! The spare resistors are too big on their own. Let's give current two ways through.",
        "After this, take the ferry to Logic Lagoon or stay here for five extra lab challenges.",
    ),
    (
        "Welcome to Logic Lagoon. Around here, a wire can carry a message. A low signal means 0. A high signal means 1.",
        "Our night light needs the opposite of the daylight sensor. Let's try a NOT gate together.",
    ),
    (
        "The lock opens only when both keepers turn their keys. I've got three shoes, but they won't let me have both keys.",
        "A gate called AND checks whether two signals are on at the same time. Let's try the controls.",
    ),
    (
        "Three boats, one distress light. Even one call must get through. Our OR gates each hear just two boats.",
    ),
    (
        "The flag crew sends messages with odd numbers of flags. How can a pair of gates spot one flag or all three?",
    ),
    ("Fog is rolling in. Keep the warning light on until both lookouts report clear skies.",),
    ("Two captains want to sail. Either can ask, but the storm sensor always gets the final say.",),
    (
        "Crates keep washing up on the beach. Count them with two lights. The second light is worth two crates!",
    ),
    (
        "We found two radio channels and one speaker. Use the third switch to choose which captain we hear.",
        f"Once the radio works, call ahead to Chip Cove. My friend {dancer.NAME} has the next watch.",
    ),
    (
        f"Welcome to Chip Cove! I'm {dancer.NAME}. I can do a full turn without spilling a drop.",
        "Meet my tiny dance partner, the microcontroller. Give it power and it'll copy every move you make with A.",
    ),
    (
        "A means go. B means freeze. Even halfway through a twirl, B wins! Can you teach the launch light that rule?",
    ),
    (
        "A rescue call! Even when the harbor is closed, the crew needs a light. Can you give C a way around the stop signal?",
    ),
    (
        "Strike a pose. Hold it... now change on the beat! A flip-flop holds a signal like that between ticks.",
    ),
    (
        "The buoy needs to blink. With A on, make it switch between light and dark on each tick. A off? Hold that pose!",
    ),
    (
        "I know the lighthouse dance by heart. Zero, one, two, three, then back to zero. That's how the ferry finds us!",
        "Our two lights count together. With A on and B off, each tick takes us one step forward. Turn B on to pause.",
    ),
)
FINALE = (
    "There! One, two, three, dark. The ferry's flashing the same pattern back at us!",
    "The ferry made it home! Take a bow, partner. We earned this one.",
)


@cache
def backdrop(region):
    area = pg.Rect(((0, 481), (640, 420), (620, 30), (0, 0))[region], (840, 515))
    island = pg.image.load(ASSETS / "island.png").convert()
    image = pg.transform.scale(island.subsurface(area), SIZE)
    image.fill((128, 150, 167), special_flags=pg.BLEND_RGB_MULT)
    # A low-resolution wooden dock, with slack ropes between the posts.
    pier = pg.Surface((320, 196), pg.SRCALPHA)
    for x in range(-10, 320, 60):
        pg.draw.lines(
            pier, "#503941", False, [(x + 4, 139), (x + 25, 147), (x + 38, 147), (x + 65, 139)], 3
        )
        pg.draw.lines(
            pier, "#dabe8a", False, [(x + 4, 138), (x + 25, 146), (x + 38, 146), (x + 65, 138)], 1
        )
        pier.fill("#342739", (x, 132, 10, 31))
        pier.fill("#835040", (x + 1, 134, 7, 29))
        pier.fill("#d88a54", (x + 2, 135, 2, 27))
        pier.fill("#efc581", (x + 1, 133, 8, 2))
        for y in (137, 140):
            pier.fill("#dabc8f", (x - 1, y, 12, 2))
    pier.fill("#392c3d", (0, 156, 320, 40))
    for row in range(3):
        y = 157 + row * 13
        for i in range(-1, 6):
            x = 65 * i + row * 26
            pier.fill(("#92523b", "#ac6642", "#945536")[(i + row) % 3], (x, y, 64, 12))
            pier.fill("#e4a063", (x, y, 64, 2))
            pier.fill("#743e30", (x + 11, y + 7, 24, 1))
            for d in (3, 58):
                pier.fill("#472f32", (x + d, y + 5, 2, 2))
                pier.fill("#cf996d", (x + d, y + 5, 1, 1))
    image.blit(pg.transform.scale(pier, SIZE), (0, 0))
    return image


def walker(c, x, t, distance, walking, right, talking):
    """Animate planted feet, knee bend and swing using the shark's three original shoes."""
    source = sprite(100, False)
    pose = pg.Surface((112, 80), pg.SRCALPHA)
    phase = distance / 96
    bob = round(1.4 * sin(6 * pi * phase)) if walking else round(1.2 * sin(4 * t))
    feet = (
        (24, 42, 21, 54, (4, 52, 24, 17)),
        (69, 40, 73, 54, (56, 52, 24, 17)),
        (47, 43, 46, 56, (29, 54, 24, 18)),
    )
    for j, (hx, hy, ax, ay, crop) in enumerate(feet):
        step = (phase + j / 3) % 1
        swing = (step - 0.5) * 2
        dx, dy = 0, 0
        if walking:
            dx = round(-6 + 24 * step if step < 0.5 else 6 * cos(pi * swing))
            dy = round(-5 * sin(pi * swing)) if step >= 0.5 else 0
        hip = (hx + 6, hy + 4 + bob)
        ankle = (ax + 6 + dx, ay + 4 + dy)
        knee = ((hip[0] + ankle[0]) // 2 - 2 + dy // 2, (hip[1] + ankle[1]) // 2)
        for color, w in (("#0b1030", 8), ("#394663", 5), ("#596a88", 2)):
            pg.draw.lines(pose, color, False, [hip, knee, ankle], w)
        pose.blit(source, (crop[0] + 6 + dx, crop[1] + 4 + dy), crop)
    body = source.subsurface((0, 0, 100, 47)).copy()
    body.fill((0, 0, 0, 0), (0, 44, 29, 3))
    body.fill((0, 0, 0, 0), (69, 41, 10, 6))
    if talking and int(t * 7) % 3 == 1:
        pg.draw.polygon(
            body, "#e2e2eb", [(10, 29), (29, 28), (33, 26), (32, 34), (25, 39), (20, 39), (15, 35)]
        )
        pg.draw.lines(body, "#2e2439", False, [(10, 29), (21, 31), (29, 29), (33, 26)], 2)
    if t % 3.3 > 3.16:
        pg.draw.rect(body, "#4c5978", (24, 19, 9, 8))
        pg.draw.lines(body, DEEP, False, [(24, 25), (28, 23), (32, 25)], 2)
    pose.blit(body, (6, 4 + bob))
    if right:
        pose = pg.transform.flip(pose, True, False)
    pg.draw.ellipse(c.screen, "#48313a", (x - 161, 639, 322, 24))
    c.screen.blit(pg.transform.scale_by(pose, 4), (x - 224, 350))


class Story:
    def __init__(self, g, after, kind):
        self.g, self.after, self.kind = g, after, kind
        self.page = 0
        self.started = self.since = g.time
        n = g.number
        self.region = g.region(n)
        if 18 <= n < FIRST_LAB:
            self.region = 3
        if kind == "hint":
            self.lines = (g.speech(),)
        elif kind == "finale":
            self.lines = FINALE
        elif n >= FIRST_LAB:
            self.lines = (
                "The storm scrambled the wiring! You can fix the crew's board or build your own. Use the drawing to trace each path.",
                g.level.dialogue,
            )
        else:
            self.lines = SCENES[n]

    def finish(self):
        self.after()
        self.g.c.targets.clear()

    def step(self, offset=1):
        if self.page + offset >= len(self.lines):
            self.finish()
            return
        self.page = max(0, self.page + offset)
        self.since = self.g.time
        self.g.c.targets.clear()

    def key(self, key):
        if key == pg.K_ESCAPE:
            self.finish()
        elif key == pg.K_LEFT:
            self.step(-1)
        elif key in (pg.K_SPACE, pg.K_RETURN, pg.K_RIGHT):
            self.step()

    def draw(self):
        g = self.g
        c = g.c
        c.screen.blit(backdrop(self.region), (0, 0))
        t = g.now
        right = self.region in (0, 2)
        age = g.time - self.started
        elapsed = g.time - self.since
        for j in range(16):
            x = (87 + j * 179) % 1254
            y = round(95 + (j * 93) % 460 + 6 * sin(t * 1.2 + j))
            if sin(t * 2 + j) > 0:
                c.box((x - 4, y, 10, 2), SUN)
                c.box((x, y - 4, 2, 10), SUN)
        stop = 248 + 33 * self.page
        dist = (
            stop
            if c.reduced_motion
            else min(stop, round(-118 + age * 320), stop - 33 + round(elapsed * 225) if self.page else stop)
        )
        enter = dancer.entrance if g.guide == dancer.NAME else walker
        enter(
            c,
            dist if right else 1280 - dist,
            t,
            dist + 118,
            dist < stop,
            right,
            not c.reduced_motion and elapsed < 3,
        )
        lab = g.number >= FIRST_LAB
        name = "The ferry returns" if self.kind == "finale" else g.level.title
        c.box((32, 28, 560, 56), DEEP)
        c.text(name, 54, 47, 18, SUN, True)
        c.button((1085, 28, 160, 49), "Skip story" if self.kind == "intro" else "Close", self.finish)
        x = 530 if right else 58
        bubble = pg.Rect(x, 226, 692, 258)
        for inset, col in ((-7, DEEP), (-3, "#da9150"), (0, "#fff8df")):
            rect = bubble.inflate(-2 * inset, -2 * inset)
            pg.draw.rect(c.screen, col, rect, border_radius=21)
            a = rect.left + 3 if right else rect.right - 3
            b = x - 59 + inset * 2 if right else x + 751 - inset * 2
            pg.draw.polygon(c.screen, col, [(a, 379 + inset), (a, 437 - inset), (b, 457 - inset)])
        c.box((x + 42, 199, 351, 53), DEEP)
        center(c, g.guide.upper(), (x + 217, 227), 16 if g.guide == dancer.NAME else 18, SUN, True)
        if self.kind == "hint":
            c.text(f"Hint {g.hints}", x + 508, 255, 18, INK)
        wrap(c, self.lines[self.page], (x + 45, 287, 603, 143), 24, INK, 8)
        for j in range(len(self.lines)):
            pg.draw.circle(c.screen, "#147566" if j == self.page else "#bfb698", (x + 55 + j * 24, 449), 6)
        c.text("Click to continue", x + 478, 433, 17, INK)
        c.targets.append((bubble, self.step))
        if self.page:
            c.button((x, 517, 147, 51), "<  Back", lambda: self.step(-1))
        last = self.page == len(self.lines) - 1
        label = "Next   >"
        if last:
            label = {"hint": "Back to board", "finale": "Island map"}.get(
                self.kind, "Lab drawing" if lab else "Continue   >"
            )
        c.button((x + 445, 517, 247, 51), label, self.step, MINT, INK)
        c.box((392, 707, 496, 42), DEEP)
        center(c, "Space to continue     •     Esc to skip", (640, 728), 17, WHITE)
