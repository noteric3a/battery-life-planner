"""Short, replayable dock scenes. Story time never advances a circuit or spends a star."""

from functools import cache
from math import cos, pi, sin

import pygame as pg

from battery_quest.common.console import INK, MINT, SIZE, WHITE
from battery_quest.island import cove_levels, lagoon_levels
from battery_quest.island import island_dancer as dancer
from battery_quest.island import island_elephant as elephant
from battery_quest.island.island_art import DEEP, GUIDE, SUN, center, sprite, wrap
from battery_quest.island.island_route import is_lab
from battery_quest.island.island_scenery import pier
from battery_quest.paths import ASSETS

SCENES = (
    (
        f"Ahoy! I'm {GUIDE}. I've got three shoes, two fins, and a lighthouse that's gone dark.",
        "I watched the storm knock out every light clear to the reef. I need to give our ferry a way home.",
        "I’ll start with a dock light. We’ll pick our parts, lay them out, and fix any crossed wires as we go.",
    ),
    (
        "I can see all three sneakers again! I owe the crew at the far end of the pier a green light, too.",
        "I’ll let you chart this one. Keep the resistor and the LED in the same loop.",
    ),
    (
        "I want to keep this lamp shipshape. I've got two small resistors in my pocket. Let’s put both to work.",
    ),
    (
        "I promised the bridge keeper a way to stop the boats. I’d put a switch in the loop, so we can open it with a click.",
    ),
    ("I want a light on either side of those rocks. If a gull knocks out one of mine, I’ll still have the other to steer by.",),
    (
        "I need half the rail voltage at my tide gauge. Any higher and it’ll tell me my sneakers are underwater. Again.",
    ),
    (
        "One last job on my pier. Each spare resistor is too big on its own. I’ll give the current two paths.",
        "I’ve got five more labs here if you’d like to stay. I can also put you on the next ferry.",
    ),
    (
        "I’ve got a puzzle for the night crew. I want the light on when the daylight signal is low.",
        "My first guess is a NOT gate. I’ll flip the sensor’s answer and see if the light follows.",
    ),
    (
        "I tried one key. Nothing! I need both keepers to turn their keys together.",
        "I’ll put that hunch in a truth table. We can predict which pair lights L before I hand you the wires.",
    ),
    (
        "I have three picking teams and one call light. I want any team to be heard. Two calls? I still want that light on.",
    ),
    (
        "I’m looking for a pattern in the crew’s flags. One up works. All three work, too. Can I spot both with two gates?",
    ),
    ("I can barely see my basket in this fog. I’ll keep the warning lit until both lookouts report clear skies.",),
    ("I have two departure calls. Either one counts. I’m checking the storm signal before I let the boat out.",),
    (
        "I’m up to two berry crates already. I want to count them with two lamps. What happens when I pair the ones?",
    ),
    (
        "I can hear two captains on one radio. I’d use a third switch to pick whose signal reaches the speaker.",
        f"Once I’ve got a clear channel, I’ll call my friend {dancer.NAME}. She’s taking the next watch.",
    ),
    (
        f"I’m {dancer.NAME}. I can finish a full turn without spilling a drop. Shall we rehearse?",
        "I’ll introduce my dance partner, the microcontroller. Once it has power, I expect it to copy each move you make with A.",
    ),
    (
        "I call A to begin and B to freeze. Even midway through a turn, I stop on cue B. I need the launch light to follow that rule.",
    ),
    (
        "I hear the rescue crew calling. I’ll give their cue, C, its own entrance. They need a light even when the harbor is closed.",
    ),
    (
        "I’ve seen you hold a pose. Now I’d like its opposite. I’ll set the flip-flop’s input before I call the tick.",
    ),
    (
        "I need a steady rehearsal beat for the buoy. With A on, I want one change on each tick. When A is off, I hold the pose.",
    ),
    (
        "I know the lighthouse steps by heart. Zero, one, two, three, back to zero. The ferry will recognize the pattern.",
        "I’ll call the count. With A on and B off, both lights take their next step together. B is my cue to hold.",
    ),
)
STORIES = {**dict(enumerate(SCENES)), **lagoon_levels.STORIES, **cove_levels.STORIES}
FINALE = (
    "I can see the ferry answering. One, two, three, dark. They caught our cue.",
    "I think that earns us a bow. We brought the ferry home, partner.",
)


@cache
def backdrop(region):
    """Frame the relevant island region behind the story dialogue."""
    area = pg.Rect(((0, 481), (640, 420), (620, 30), (0, 0))[region], (840, 515))
    island = pg.image.load(ASSETS / "island.png").convert()
    image = pg.transform.scale(island.subsurface(area), SIZE)
    image.fill((128, 150, 167), special_flags=pg.BLEND_RGB_MULT)
    image.blit(pg.transform.scale(pier(), SIZE), (0, 0))
    return image


def shark_pose(t, distance, walking, right, talking):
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
    return pose


def walker(c, x, t, distance, walking, right, talking):
    """Draw the shark's current walking or talking pose above its shadow."""
    pose = shark_pose(t, distance, walking, right, talking)
    pg.draw.ellipse(c.screen, "#48313a", (x - 161, 639, 322, 24))
    c.screen.blit(pg.transform.scale_by(pose, 4), (x - 224, 350))


class Story:
    """Stage the guide and dialogue for one campaign scene."""

    def __init__(self, g, after, kind):
        """Select the scene's dialogue and remember where play resumes afterward."""
        self.g, self.after, self.kind = g, after, kind
        self.page = 0
        self.started = self.since = g.time
        n = g.number
        self.region = g.story_region
        if kind == "finale":
            self.lines = FINALE
        elif is_lab(n):
            self.lines = (
                "I’ve got storm-tangled wiring. I’ll show you the drawing so you can trace the crew’s board or build your own.",
                g.level.dialogue,
            )
        else:
            self.lines = STORIES[n]

    def finish(self):
        """Run the continuation and clear the story's clickable targets."""
        self.after()
        self.g.c.targets.clear()

    def step(self, offset=1):
        """Move between dialogue pages or finish after the final line."""
        if self.page + offset >= len(self.lines):
            self.finish()
            return
        self.page = max(0, self.page + offset)
        self.since = self.g.time
        self.g.c.targets.clear()

    def key(self, key):
        """Handle keyboard requests to skip the scene or navigate its dialogue."""
        if key == pg.K_ESCAPE:
            self.finish()
        elif key == pg.K_LEFT:
            self.step(-1)
        elif key in (pg.K_SPACE, pg.K_RETURN, pg.K_RIGHT):
            self.step()

    def draw(self):
        """Present the current story frame, character and dialogue controls."""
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
        enter = {dancer.NAME: dancer.entrance, elephant.NAME: elephant.entrance}.get(g.guide, walker)
        enter(
            c,
            dist if right else 1280 - dist,
            t,
            dist + 118,
            dist < stop,
            right,
            not c.reduced_motion and elapsed < 3,
        )
        lab = is_lab(g.number)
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
        center(c, g.guide.upper(), (x + 217, 227), 18 if g.guide == GUIDE else 16, SUN, True)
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
            label = "Island map" if self.kind == "finale" else "Lab drawing" if lab else "Continue   >"
        c.button((x + 445, 517, 247, 51), label, self.step, MINT, INK)
        c.box((392, 707, 496, 42), DEEP)
        center(c, "Space to continue     •     Esc to skip", (640, 728), 17, WHITE)
