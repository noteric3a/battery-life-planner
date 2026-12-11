"""A visiting guide over the player's existing board or measurement bench."""

import pygame as pg

from battery_quest.common.console import INK, MINT, WHITE, font
from battery_quest.common.speech import LETTERS_PER_SECOND, dim_scene, visible_letters
from battery_quest.island import island_dancer as dancer
from battery_quest.island import island_elephant as elephant
from battery_quest.island.island_art import DEEP, SEA, SUN, center, wrap
from battery_quest.island.island_story import cue_expression, shark_pose
from battery_quest.meter_bay import triple_t

ENTER, LEAVE = 0.68, 0.56
# Leave the entire board visible, with a separate lane for the widest guide pose.
GUIDE_SLOT = pg.Rect(36, 604, 260, 162)
BUBBLE = pg.Rect(330, 625, 852, 130)
TIP_X = BUBBLE.left - 22
TEXT_BOX = pg.Rect(351, 648, 810, 55)


def guide_pose(guide, t, distance, walking, right, talking, *, expression=None):
    """Use the same footfalls and gestures when a guide visits a board or lesson."""
    artist = {elephant.NAME: elephant, dancer.NAME: dancer, triple_t.NAME: triple_t}.get(guide)
    if artist:
        return artist.hint_pose(t, distance, walking, right, talking, expression=expression)
    pose = shark_pose(t, distance * 1.6, walking, right, talking, expression=expression)
    return pg.transform.scale_by(pose, 2.1), -6


def practice_coach(c, guide, prompt, bounds, now, entered, speech, *, reaction=None):
    """Walk into an open lane and say what to try in the current activity."""
    age = now - entered
    progress = 1 if c.reduced_motion else min(1, age / ENTER)
    count = speech.letters(c, prompt, now, not_before=entered + ENTER)
    cue_age = 0 if c.reduced_motion else max(0, now - speech.started)
    talking = progress == 1 and count < len(prompt)
    if count < len(prompt):
        dim_scene(c)
    distance = round((bounds.centerx + 145) * progress)
    x = distance - 145
    expression = None
    if progress == 1:
        expression = cue_expression(cue_age) if reaction is None else cue_expression(reaction, pleased=True)
    image, lift = guide_pose(
        guide, 0 if c.reduced_motion else age, distance, progress < 1, True, talking, expression=expression,
    )
    floor = bounds.bottom
    width = image.get_width() * 2 // 3
    pg.draw.ellipse(c.screen, DEEP, (x - width // 2, floor - 7, width, 11))
    c.screen.blit(image, image.get_rect(midbottom=(x, floor - lift)))
    if progress < 1:
        return
    bubble = pg.Rect(bounds.left, bounds.top, bounds.width, 120)
    for extra, ink in ((4, DEEP), (2, "#d6934c"), (0, "#fff8df")):
        pg.draw.rect(c.screen, ink, bubble.inflate(2 * extra, 2 * extra), border_radius=12)
        tail = ((x - 25, bubble.bottom - 4), (x + 18, bubble.bottom + 25 + extra), (x + 19, bubble.bottom - 4))
        pg.draw.polygon(c.screen, ink, tail)
    wrap(c, prompt, (bubble.x + 18, bubble.y + 17, bubble.w - 36, bubble.h - 29), 18, INK, visible=count)


class HintVisit:
    """Keep the board or bench visible while a guide speaks."""

    def __init__(self, c, guide, title, lines):
        """Keep camera position, probe readings and unfinished wires visible behind the guide."""
        self.c, self.guide, self.title = c, guide, title
        self.board = c.screen.copy()
        self.shade = pg.Surface(self.board.get_size())
        self.shade.fill("#041525")
        # Fade out the toolbar and the tiny footer portrait behind the walking sprite.
        self.floor = pg.Surface((self.board.get_width(), 180), pg.SRCALPHA)
        for y in range(180):
            self.floor.fill((5, 23, 40, min(255, y * 4)), (0, y, self.floor.get_width(), 1))
        self.lines = lines
        self.page = 0
        self.age = self.read = 0
        self.leaving = None
        self.paused = c.reduced_motion
        c.targets.clear()

    @property
    def duration(self):
        """Give longer dialogue more time and always allow at least six seconds."""
        return max(6, 2 + 0.36 * len(self.lines[self.page].split()))

    @property
    def entering(self):
        """Skip the walk entirely for players who prefer reduced motion."""
        return not self.c.reduced_motion and self.age < ENTER

    def step(self, offset=1):
        """Show another page of the same hint without charging another star."""
        self.c.targets.clear()
        if self.page + offset >= len(self.lines):
            self.leave()
        else:
            self.page = max(0, self.page + offset)
            self.read = 0

    def leave(self):
        """Retire the dialogue controls before the guide turns toward the exit."""
        self.c.targets.clear()
        self.leaving = LEAVE * (1 - self.age / ENTER) if self.entering else 0

    def pause(self):
        """Hold the current page until the player resumes or advances manually."""
        self.paused = not self.paused
        if self.paused:
            self.read = max(self.read, len(self.lines[self.page]) / LETTERS_PER_SECOND)

    def advance(self, dt):
        """Return True once the guide has walked clear of the board."""
        before = self.age
        self.age += dt
        if self.leaving is not None:
            self.leaving += dt
        elif not self.paused:
            self.read += dt if self.c.reduced_motion else max(0, self.age - max(before, ENTER))
            while self.read >= self.duration:
                extra = self.read - self.duration
                self.step()
                if self.leaving is not None:
                    self.leaving = extra
                    break
                self.read = extra
        return self.leaving is not None and (self.c.reduced_motion or self.leaving >= LEAVE)

    def event(self, event):
        """Consume board input while the guide is on screen, including during the exit."""
        if self.leaving is not None:
            return
        if event.type == pg.KEYDOWN:
            if getattr(event, "repeat", False):
                return
            if event.key == pg.K_ESCAPE:
                self.leave()
            elif event.key == pg.K_LEFT:
                self.step(-1)
            elif event.key in (pg.K_SPACE, pg.K_RETURN, pg.K_RIGHT):
                if self.entering:
                    self.age = ENTER
                else:
                    self.step()
        elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            if self.entering:
                self.age = ENTER
            elif BUBBLE.collidepoint(event.pos):
                self.c.hit(event.pos)
            else:
                self.leave()

    def draw(self):
        """Walk in from the left, speak at the board edge, then turn and retrace the path."""
        c = self.c
        c.targets.clear()
        c.screen.blit(self.board, (0, 0))
        exiting = self.leaving is not None
        walking = self.entering or exiting
        progress = self.age / ENTER if self.entering else 1
        if exiting:
            progress = max(0, 1 - self.leaving / LEAVE)
        triple = self.guide == triple_t.NAME
        self.shade.set_alpha(round(145 * min(1, progress * 1.7)))
        c.screen.blit(self.shade, (0, 0))
        self.floor.set_alpha(round(255 * min(1, progress * 1.7)))
        c.screen.blit(self.floor, (0, 604))
        # Bring Triple T's narrower silhouette closer to the end of the speech bubble.
        distance = round((GUIDE_SLOT.right + 52 if triple else GUIDE_SLOT.right) * progress)
        x = distance - GUIDE_SLOT.width // 2
        t = 0 if c.reduced_motion else self.age
        talking = (
            not walking and not c.reduced_motion and not self.paused and self.read < self.duration * 0.83
        )
        expression = None if walking else cue_expression(self.read, pleased=self.title == "Reading logged")
        image, lift = guide_pose(self.guide, t, distance, walking, not exiting, talking, expression=expression)
        width = image.get_width() * 2 // 3
        pg.draw.ellipse(c.screen, "#061420", (x - width // 2, 754, width, 13))
        c.screen.blit(image, image.get_rect(midbottom=(x, 761 - lift)))
        if not walking:
            self.dialogue()

    def dialogue(self):
        """Keep the hint and its reading controls below the breadboard contacts."""
        c = self.c
        for extra, ink in ((6, DEEP), (3, "#d6934c"), (0, "#fff8df")):
            box = BUBBLE.inflate(2 * extra, 2 * extra)
            pg.draw.rect(c.screen, ink, box, border_radius=16)
            pg.draw.polygon(c.screen, ink, [(334, 655 - extra), (TIP_X - extra, 671), (334, 687 + extra)])
        c.box((350, 610, 354, 32), DEEP)
        center(c, self.guide.upper(), (527, 626), 16, SUN, True)
        label = self.title
        if len(self.lines) > 1:
            label += f"  ·  {self.page + 1} / {len(self.lines)}"
        width = max(156, font(16).size(label)[0] + 24)
        c.box((704, 610, width, 32), SEA)
        center(c, label, (704 + width // 2, 626), 16, WHITE)
        text = self.lines[self.page]
        count = len(text) if self.paused else visible_letters(c, text, self.read)
        if font(22).size(text)[0] <= TEXT_BOX.width:
            c.text(text[:count], TEXT_BOX.left, TEXT_BOX.centery - font(22).get_height() // 2, 22, INK)
        else:
            wrap(c, text, TEXT_BOX, 22, INK, 2, visible=count)
        c.button((351, 708, 105, 34), "Resume" if self.paused else "Pause", self.pause, SEA, WHITE)
        c.box((475, 723, 313, 5), "#e4d7b8")
        c.box((475, 723, round(313 * (1 - self.read / self.duration)), 5), "#1a8d7e")
        if self.page:
            c.button((873, 708, 115, 34), "<  Back", lambda: self.step(-1), SEA, WHITE)
        last = self.page == len(self.lines) - 1
        c.button((1001, 708, 160, 34), "Got it" if last else "Next  >", self.step, MINT, INK)
