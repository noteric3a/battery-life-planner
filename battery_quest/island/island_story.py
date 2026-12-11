"""Short, replayable dock scenes. Story time never advances a circuit or spends a star."""

from functools import cache
from math import cos, pi, sin

import pygame as pg

from battery_quest.common.console import INK, MINT, SIZE, WHITE
from battery_quest.common.speech import dim_scene, visible_letters
from battery_quest.island import cove_levels, lagoon_levels
from battery_quest.island import island_dancer as dancer
from battery_quest.island import island_elephant as elephant
from battery_quest.island.island_art import DEEP, GUIDE, SUN, center, pixel_scenery, sprite, wrap
from battery_quest.island.island_route import is_lab
from battery_quest.island.island_scenery import COVE, LAGOON, PIER, POINT, foreground, landscape
from battery_quest.paths import ASSETS

STAGE_START, STAGE_STOP, WALK_SPEED = -245, 248, 420
WALK_IN = (STAGE_STOP - STAGE_START) / WALK_SPEED

SCENES = (
    (
        f"Ahoy, crew! I’m {GUIDE}. Three shoes on the dock and a great fat zero for lighthouse beams.",
        "Wind knocked us dark clear to the reef, light by light. I’ve got a ferry out there that needs a way back to my pier.",
        "Come tie up here with me. We’ll pick our parts, run our first line, and untangle any crossed wires together.",
    ),
    (
        "There go my sneakers, bright as paint again! Now we owe the crew down the pier a green lamp.",
        "Take the helm on this one. I need the resistor and the LED along the same route, out and back.",
    ),
    (
        "I’ve got two little resistors rattling around in my pocket. Let’s string them end to end and keep that lamp shipshape.",
    ),
    (
        "Hold that boat! I promised the keeper a way to stop the light. Give me a switch in the loop and we’ll open it with a click.",
    ),
    (
        "Two rocks, two lights to steer by. Give each of my buoys a path of its own and I’ll have one left when a gull takes the other.",
    ),
    (
        "Half the rail voltage on my tide gauge, crew. Give it the full lot and I’ll be sailing in water up to my shoelaces. Again.",
    ),
    (
        "One last run up my pier! Each spare resistor’s too big alone, so we’ll give the current two ways through.",
        "Ferry’s ready when you are. I can see you aboard or take you round five more labs along my dock.",
    ),
    (
        "Wait. Daylight low, lamp on? That’s the pattern the night crew wants me to make.",
        "My bet’s on NOT. I’ll flip the sensor’s answer. Then I’ll try it both ways.",
    ),
    (
        "One key. Nothing. The other? Still nothing. My bet is both keepers together.",
        "I want to know before I wire it. I’ll put all four guesses in a truth table. See which one gets a 1.",
    ),
    (
        "Three picking teams. One lamp. My test is easy. One caller should light it. Two callers? I still want it lit.",
    ),
    (
        "One up. Yes. Two up? No. Three? Yes again. I think I can spot that pattern with two gates.",
    ),
    ("Where’d my basket go? This fog’s thick. I want the warning on until both lookouts say clear.",),
    ("Either captain can call. Got it. Now I want to try something. Will a storm signal block both calls?",),
    (
        "One crate. Two crates. I’ve only got two little lamps. What if I count pairs and singles separately?",
    ),
    (
        "I hear both captains. On one speaker. What if C picks one voice at a time?",
        f"I’ve got a test for our clear channel. I’ll call {dancer.NAME}. She’s taking the next watch.",
    ),
    (
        f"I am {dancer.NAME}. I can take a full turn and leave the coffee undisturbed. Shall we begin at the top?",
        "First the supply, then the entrance. Once my microcontroller has power, I expect it to follow each cue from A.",
    ),
    (
        "I begin on cue A. On cue B, I hold, even halfway through a turn. Please rehearse both cues together and watch the launch light.",
    ),
    (
        "I have held the harbor at a stop. The rescue crew still has an entrance on cue C. I would like their beacon to light when they call.",
    ),
    (
        "Please prepare the opposite pose at the flip-flop’s input. I would like the light to hold its last pose until I call the beat.",
    ),
    (
        "While A is on, I call one change per tick. When A goes low, I hold. Keep the buoy light on precisely that count, please.",
    ),
    (
        "I shall take the lighthouse through four positions. Zero, one, two, three, then back to the opening pose. The ferry knows the count.",
        "When A gives the go cue and B is off, I take one step with both lights on the same beat. At B, the ensemble holds.",
    ),
)
STORIES = {**dict(enumerate(SCENES)), **lagoon_levels.STORIES, **cove_levels.STORIES}
FINALE = (
    "I see our count returning from the ferry. One, two, three, dark. Right on cue.",
    "The ferry is home. We may take our bow now, partner.",
)


@cache
def backdrop(region):
    """Set each scene in the guide's world, with room to walk in front."""
    coast = (PIER, LAGOON, COVE, POINT)[region]
    if coast == PIER:
        island = pg.image.load(ASSETS / "island.png").convert()
        image = pixel_scenery(island.subsurface((0, 481, 840, 515)), SIZE)
    else:
        image = pg.transform.scale(landscape(coast), SIZE)
    image.fill((128, 150, 167), special_flags=pg.BLEND_RGB_MULT)
    image.blit(pg.transform.scale(foreground(coast), SIZE), (0, 0))
    return image


def cue_expression(age, *, pleased=False):
    """Give a guide a reaction at the start of a cue and room to settle afterward."""
    if pleased and age < 1.35:
        return "pleased"
    if age < 0.95 or 1.7 < age < 2.3:
        return "ponder"
    return None


def shark_pose(t, distance, walking, right, talking, *, expression=None):
    """Animate planted feet, knee bend and swing using the shark's three original shoes."""
    source = sprite(100, False)
    pose = pg.Surface((112, 80), pg.SRCALPHA)
    phase = distance / 96
    bob = round(1.4 * sin(6 * pi * phase)) if walking else round(1.2 * sin(4 * t))
    if expression == "pleased" and not walking:
        bob = -round(3 * sin(5 * t) ** 2)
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
    if expression == "ponder" or (talking and expression != "pleased" and int(t * 7) % 3 == 1):
        pg.draw.polygon(
            body, "#e2e2eb", [(10, 29), (29, 28), (33, 26), (32, 34), (25, 39), (20, 39), (15, 35)]
        )
        pg.draw.lines(body, "#2e2439", False, [(10, 29), (21, 31), (29, 29), (33, 26)], 2)
    if expression == "ponder":
        pg.draw.lines(body, "#293047", False, [(22, 19), (26, 17), (32, 18)], 2)
        pg.draw.line(body, "#b4c0da", (24, 20), (29, 20), 2)
    elif expression == "pleased" or t % 3.3 > 3.16:
        pg.draw.rect(body, "#4c5978", (24, 19, 9, 8))
        pg.draw.lines(body, DEEP, False, [(24, 25), (28, 21 if expression else 23), (32, 25)], 2)
    pose.blit(body, (6, 4 + bob))
    if right:
        pose = pg.transform.flip(pose, True, False)
    return pose


def walker(c, x, t, distance, walking, right, talking, *, expression=None):
    """Draw the shark's current walking or talking pose above its shadow."""
    pose = shark_pose(t, distance, walking, right, talking, expression=expression)
    pg.draw.ellipse(c.screen, "#48313a", (x - 161, 639, 322, 24))
    c.screen.blit(pg.transform.scale_by(pose, 4), (x - 224, 350))


class Story:
    """Stage the guide and dialogue for one campaign scene."""

    def __init__(self, g, after, kind, *, concept=None):
        """Select the scene's dialogue and remember where play resumes afterward."""
        self.g, self.after, self.kind = g, after, kind
        self.concept = concept
        self.page = 0
        self.started = self.since = g.time
        n = g.number
        self.region = g.story_region
        if kind == "lesson":
            self.lines = (concept[1],)
        elif kind == "finale":
            self.lines = FINALE
        elif is_lab(n):
            self.lines = (
                "The storm tangled our lines. I’ll lay the drawing on the dock so we can trace what the crew left or rig a board of our own.",
                g.level.dialogue,
            )
        else:
            self.lines = STORIES[n]
            if concept:
                self.lines += (concept[1],)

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
        elif key in (pg.K_SPACE, pg.K_RETURN, pg.K_KP_ENTER, pg.K_RIGHT):
            waiting_for_guide = (
                self.kind == "lesson" and not self.g.c.reduced_motion and self.g.time - self.started < WALK_IN
            )
            if waiting_for_guide:
                self.started = self.g.time - WALK_IN - 0.01
                self.since = self.g.time
            else:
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
        last = self.page == len(self.lines) - 1
        concept = self.concept if last else None
        if not concept:
            for j in range(16):
                x = (87 + j * 179) % 1254
                y = round(95 + (j * 93) % 460 + 6 * sin(t * 1.2 + j))
                if sin(t * 2 + j) > 0:
                    c.box((x - 4, y, 10, 2), SUN)
                    c.box((x, y - 4, 2, 10), SUN)
        dim_scene(c)
        # Stay beside the bubble when a story hands off to its lesson.
        page = self.page - int(bool(concept) and self.kind != "lesson")
        stop = STAGE_STOP + 33 * page
        page_walk = min(33, round(elapsed * 225)) if page and not concept else 33
        dist = (
            stop
            if c.reduced_motion
            else min(round(STAGE_START + age * WALK_SPEED), stop - 33 + page_walk)
        )
        enter = {dancer.NAME: dancer.entrance, elephant.NAME: elephant.entrance}.get(g.guide, walker)
        enter(
            c,
            dist if right else 1280 - dist,
            t,
            dist - STAGE_START,
            dist < stop,
            right,
            not c.reduced_motion and elapsed < 3,
            expression=cue_expression(
                0 if c.reduced_motion else elapsed, pleased=self.kind == "finale",
            ) if dist == stop else None,
        )
        lab = is_lab(g.number)
        name = "The ferry returns" if self.kind == "finale" else g.level.title
        if concept:
            name = concept[0]
        c.box((32, 28, 560, 56), DEEP)
        c.text(name, 54, 47, 18, SUN, True, width=516)
        skip = {"intro": "Skip story", "lesson": "Skip explanation", "finale": "Close"}[self.kind]
        c.button((1054, 28, 191, 49), skip, self.finish)
        if self.kind == "lesson" and dist < stop:
            return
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
        words = self.lines[self.page]
        speech_age = elapsed if self.page else elapsed - WALK_IN
        count = visible_letters(c, words, speech_age)
        wrap(c, words, (x + 45, 287, 603, 143), 24, INK, 8, visible=count)
        if len(self.lines) > 1:
            for j in range(len(self.lines)):
                pg.draw.circle(c.screen, "#147566" if j == self.page else "#bfb698", (x + 55 + j * 24, 449), 6)
        if not concept:
            c.text("Click to continue", x + 478, 433, 17, INK)
        c.targets.append((bubble, self.step))
        if self.page:
            c.button((x, 517, 147, 51), "<  Back", lambda: self.step(-1))
        label = "Next   >"
        if last:
            if self.kind == "finale":
                label = "Island map"
            elif lab:
                label = "Lab drawing"
            else:
                label = "Try it   >" if concept else "Continue   >"
        c.button((x + 445, 517, 247, 51), label, self.step, MINT, INK)
        c.box((392, 707, 496, 42), DEEP)
        center(c, "Space to continue     •     Esc to skip", (640, 728), 17, WHITE)
