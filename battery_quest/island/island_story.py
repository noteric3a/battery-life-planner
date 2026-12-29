"""Short, replayable dock scenes. Story time never advances a circuit or spends a star."""

from functools import cache
from math import cos, pi, sin

import pygame as pg

from battery_quest.common.console import INK, MINT, SIZE, WHITE
from battery_quest.island import aurora_levels, cove_levels, lagoon_levels
from battery_quest.island import six_seven
from battery_quest.island import island_dancer as dancer
from battery_quest.island import island_elephant as elephant
from battery_quest.island.aurora_story import draw_sky
from battery_quest.island.island_art import DEEP, GUIDE, SUN, center, pixel_scenery, sprite, wrap
from battery_quest.island.island_route import is_lab
from battery_quest.island.island_scenery import STORY_COASTS, PIER, foreground, landscape
from battery_quest.paths import ASSETS

CHARACTERS_PER_SECOND = 56

SCENES = (
    (
        f"Ahoy, crew! I’m {GUIDE}. Three shoes on the dock and a great fat zero for lighthouse beams.",
        "Wind knocked us dark clear to the reef, light by light. I’ve got a ferry out there that needs a way back to my pier.",
        "I set out a lamp and resistor. Come down to the board and I'll show you where to start.",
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
        "Ferry’s ready when you are. I can see you aboard or take you round five bonus levels along my dock.",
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
        "The workshop has one fan for three benches. Any bench can start it. If two benches ask, the fan should keep running when one stops.",
    ),
    (
        "The dock radio adds a check bit to each message. If a single bit flips on the way, I want the receiver to ask for a resend.",
    ),
    ("Where’d my basket go? This fog’s thick. I want the warning on until both lookouts say clear.",),
    ("Either bench can ask for a sample. The tray has a sensor that tells the feeder when it’s full. "
     "Can you keep the belt stopped when both benches ask and the tray has no room?",),
    (
        "One crate. Two crates. I’ve only got two little lamps. What if I count pairs and singles separately?",
    ),
    (
        "A and B are sending signals to one lamp. Let’s use C to pick which signal gets through.",
        f"I’ve got a test for our clear channel. I’ll call {dancer.NAME}. She’s taking the next watch.",
    ),
    (
        f"I am {dancer.NAME}. I can take a full turn and leave the coffee undisturbed. Shall we begin at the top?",
        "First the supply, then the entrance. Once my microcontroller has power, I expect it to follow each cue from A.",
    ),
    (
        "The greenhouse needs water. A calls for the pump. When the tank runs low, B calls a stop.",
        "Watch the tank while the plants are still asking. Can you make the pump stop before it runs dry?",
    ),
    (
        "The regular radio can be muted. The rescue crew needs a way to call even then. Does their signal reach the beacon?",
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
STORIES = {**dict(enumerate(SCENES)), **lagoon_levels.STORIES, **cove_levels.STORIES, **aurora_levels.STORIES}
FINALE = (
    "I see our count returning from the ferry. One, two, three, dark. Right on cue.",
    "The ferry is home. We may take our bow now, partner.",
)

# The speaker carries the intent of the line through the pauses between words.
MOODS = {
    0: ("warm", "alert", "warm"),
    7: ("alert", "explain"),
    15: ("warm", "explain"),
    16: ("warm", "alert"),
    17: ("alert",),
    20: ("warm", "explain"),
    29: ("alert", "explain"),
    39: ("alert", "explain"),
    46: ("warm", "alert"),
    48: ("alert",),
    49: ("explain",),
    50: ("alert", "warm"),
}


@cache
def backdrop(region):
    """Set each scene in the guide's world, with room to walk in front."""
    coast = STORY_COASTS[region]
    if coast == PIER:
        island = pg.image.load(ASSETS / "island.png").convert()
        image = pixel_scenery(island.subsurface((0, 481, 840, 515)), SIZE)
    else:
        image = pg.transform.scale(landscape(coast), SIZE)
    image.fill((128, 150, 167), special_flags=pg.BLEND_RGB_MULT)
    image.blit(pg.transform.scale(foreground(coast), SIZE), (0, 0))
    return image


def shark_pose(t, distance, walking, right, talking, *, reaction=None, mood=None, voice=0):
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
    if mood and (voice or mood == "alert"):
        # Reuse the real jaw outline. A worried mouth stays narrow; an accented
        # syllable opens the lower jaw instead of painting over the upper lip.
        pg.draw.polygon(
            body, "#e2e2eb", [(10, 29), (29, 28), (33, 26), (32, 34), (25, 39), (20, 39), (15, 35)]
        )
        lip = [(11, 29), (20, 30), (27, 29), (32, 27)]
        if mood == "alert":
            lip = [(12, 30), (21, 29), (28, 30), (32, 32)]
        if voice:
            pg.draw.polygon(body, "#302039", [*lip, (26, 32 + voice), (21, 32 + voice), (16, 32)])
            if voice == 2:
                body.fill("#ef9294", (21, 33, 5, 1))
        pg.draw.lines(body, "#302039", False, lip, 2)
    elif talking and mood is None and int(t * 7) % 3 == 1:
        pg.draw.polygon(
            body, "#e2e2eb", [(10, 29), (29, 28), (33, 26), (32, 34), (25, 39), (20, 39), (15, 35)]
        )
        pg.draw.lines(body, "#2e2439", False, [(10, 29), (21, 31), (29, 29), (33, 26)], 2)
    if reaction == "bulb":
        body.fill("#4c5978", (24, 19, 9, 8))
        pg.draw.lines(body, DEEP, False, [(24, 24), (28, 20), (32, 24)], 2)
        body.fill("#f09688", (31, 26, 3, 1))
    elif reaction == "?":
        # A questioning eyebrow and a small round mouth between syllables.
        pg.draw.lines(body, DEEP, False, [(23, 18), (27, 15), (32, 16)], 2)
        if not voice:
            pg.draw.polygon(body, "#e2e2eb", [(10, 29), (29, 28), (33, 26), (32, 34), (25, 39), (20, 39), (15, 35)])
            pg.draw.ellipse(body, "#302039", (19, 29, 7, 6))
            body.fill("#ef7986", (21, 33, 3, 1))
    elif mood == "alert":
        pg.draw.lines(body, DEEP, False, [(23, 18), (27, 16), (33, 18)], 2)
    elif t % 3.3 > 3.16:
        pg.draw.rect(body, "#4c5978", (24, 19, 9, 8))
        pg.draw.lines(body, DEEP, False, [(24, 25), (28, 23), (32, 25)], 2)
    pose.blit(body, (6, 4 + bob))
    if right:
        pose = pg.transform.flip(pose, True, False)
    return pose


def walker(c, x, t, distance, walking, right, talking, *, mood, voice):
    """Draw the shark's current walking or talking pose above its shadow."""
    pose = shark_pose(t, distance, walking, right, talking, mood=mood, voice=voice)
    pg.draw.ellipse(c.screen, "#48313a", (x - 161, 639, 322, 24))
    c.screen.blit(pg.transform.scale_by(pose, 4), (x - 224, 350))


def speech_frame(line, characters, elapsed):
    """Rest the mouth at punctuation and between lines."""
    if not 0 < characters < len(line):
        return 0
    if any(mark in ".,!?;:…" for mark in line[max(0, characters - 5):characters]):
        return 0
    return 1 + int(elapsed * 8) % 2


class Story:
    """Stage the guide and dialogue for one campaign scene."""

    paper = "#fff8df"

    def __init__(self, g, after, kind):
        """Select the scene's dialogue and remember where play resumes afterward."""
        self.g, self.after, self.kind = g, after, kind
        self.page = 0
        self.started = self.since = g.time
        self.revealed = g.c.reduced_motion
        self.completed_pages = set()
        n = g.number
        self.region = g.story_region
        self.bubble = pg.Rect(530 if self.region in (0, 2) else 58, 226, 692, 258)
        self.text_area = pg.Rect(self.bubble.left + 45, 287, 603, 143)
        if kind == "finale":
            self.lines = aurora_levels.FINALE if n in aurora_levels.STORIES else FINALE
        elif is_lab(n):
            self.lines = (
                "The storm tangled our lines. I’ll lay the drawing on the dock so we can trace what the crew left or rig a board of our own.",
                g.level.dialogue,
            )
        else:
            self.lines = STORIES[n]

    def finish(self):
        """Run the continuation and clear the story's clickable targets."""
        self.after()
        self.g.c.targets.clear()

    @property
    def visible_characters(self):
        """Read the reveal from the same clock as the guide's animation."""
        length = len(self.lines[self.page])
        if self.revealed or self.g.c.reduced_motion:
            return length
        elapsed = max(0, self.g.time - self.since)
        return min(length, int(elapsed * CHARACTERS_PER_SECOND))

    def continue_line(self):
        """Complete the current message before accepting the next page turn."""
        if self.visible_characters < len(self.lines[self.page]):
            self.revealed = True
        else:
            self.step()

    @property
    def mood(self):
        if self.kind == "finale":
            return "warm"
        moods = MOODS.get(self.g.number, ())
        return moods[self.page] if self.page < len(moods) else "explain"

    def voice(self, characters):
        """Hold the mouth on punctuation, a fully revealed line, or a reread."""
        return speech_frame(self.lines[self.page], characters, self.g.time - self.since)

    def step(self, offset=1):
        """Move between dialogue pages or finish after the final line."""
        if self.page + offset >= len(self.lines):
            self.finish()
            return
        if self.visible_characters == len(self.lines[self.page]):
            self.completed_pages.add(self.page)
        self.page = max(0, self.page + offset)
        self.since = self.g.time
        self.revealed = offset < 0 or self.page in self.completed_pages or self.g.c.reduced_motion
        self.g.c.targets.clear()

    def key(self, key):
        """Handle keyboard requests to skip the scene or navigate its dialogue."""
        x = self.bubble.left
        if key == pg.K_ESCAPE:
            self.g.c.press((1165, 52))
            self.finish()
        elif key in (pg.K_LEFT, pg.K_BACKSPACE) and self.page:
            self.g.c.press((x + 73, 542))
            self.step(-1)
        elif key in (pg.K_SPACE, pg.K_RETURN, pg.K_KP_ENTER, pg.K_RIGHT):
            self.g.c.press((x + 568, 542))
            self.continue_line()

    def draw(self):
        """Present the current story frame, character and dialogue controls."""
        g = self.g
        c = g.c
        c.board_buttons = True
        c.screen.blit(backdrop(self.region), (0, 0))
        t = g.now
        right = self.region in (0, 2)
        age = g.time - self.started
        elapsed = g.time - self.since
        if c.reduced_motion:
            self.revealed = True
        characters = self.visible_characters
        line = self.lines[self.page]
        typing = characters < len(line)
        for j in range(16):
            x = (87 + j * 179) % 1254
            y = round(95 + (j * 93) % 460 + 6 * sin(t * 1.2 + j))
            if sin(t * 2 + j) > 0:
                c.box((x - 4, y, 10, 2), SUN)
                c.box((x, y - 4, 2, 10), SUN)
        stop = 248 + 33 * self.page
        start = -245
        # Reverse a step from the guide's current position when the player
        # rereads a line. Never pull the guide ahead of the initial walk.
        page = c.menu.motion(c, (self, "line"), self.page, .23).value(c.animation_time)
        dist = stop if c.reduced_motion else min(round(start + age * 525), 248 + round(33 * page))
        performance = {"mood": self.mood, "voice": self.voice(characters)}
        pair = draw_sky(g, self.page, elapsed, self.kind == "finale") if g.number in aurora_levels.STORIES else None
        if pair:
            # Start under the lamps so both mittens are visible from the first beat.
            six_seven.signal(c, 1020, 649, 322, pair, t, **performance)
        else:
            enter = {six_seven.NAME: six_seven.entrance, dancer.NAME: dancer.entrance,
                     elephant.NAME: elephant.entrance}.get(g.guide, walker)
            # Let the dancer finish her pointing gesture even on a short or skipped line.
            pointing = g.guide == dancer.NAME and not c.reduced_motion and elapsed < 3
            enter(c, dist if right else 1280 - dist, t, dist - start, dist != stop, right, typing or pointing,
                  **performance)
        lab = is_lab(g.number)
        name = "The ferry returns" if self.kind == "finale" else g.level.title
        c.box((32, 28, 560, 56), DEEP)
        c.text(name, 54, 47, 18, SUN, True)
        c.button((1085, 28, 160, 49), "Skip story" if self.kind == "intro" else "Close", self.finish)
        bubble = self.bubble
        x = bubble.left
        for inset, col in ((-7, DEEP), (-3, "#da9150"), (0, self.paper)):
            rect = bubble.inflate(-2 * inset, -2 * inset)
            pg.draw.rect(c.screen, col, rect, border_radius=21)
            a = rect.left + 3 if right else rect.right - 3
            b = x - 59 + inset * 2 if right else x + 751 - inset * 2
            pg.draw.polygon(c.screen, col, [(a, 379 + inset), (a, 437 - inset), (b, 457 - inset)])
        c.box((x + 42, 199, 351, 53), DEEP)
        center(c, g.guide.upper(), (x + 217, 227), 18 if g.guide == GUIDE else 16, SUN, True)
        wrap(c, line, self.text_area, 30 if c.small_window else 24, INK, 8, characters=characters)
        for j in range(len(self.lines)):
            pg.draw.circle(c.screen, "#147566" if j == self.page else "#bfb698", (x + 55 + j * 24, 449), 6)
        spot = x + 55 + round(page * 24)
        c.box((spot - 7, 460, 14, 3), "#147566")
        action = "finish line" if typing else "continue"
        c.text(f"Click to {action}", x + 478, 433, 17, INK)
        c.targets.append((bubble, self.continue_line))
        if self.page:
            c.button((x, 517, 147, 51), "< Back", lambda: self.step(-1), picture="back")
        last = self.page == len(self.lines) - 1
        label = "Next   >"
        if typing:
            label = "Finish line"
        elif last:
            label = "Island map" if self.kind == "finale" else "Circuit drawing" if lab else "Continue   >"
        c.button((x + 445, 517, 247, 51), label, self.continue_line, MINT, INK, picture="play")
        c.box((392, 707, 496, 42), DEEP)
        center(c, f"Space to {action}     •     Esc to skip", (640, 728), 21 if c.small_window else 17, WHITE)
