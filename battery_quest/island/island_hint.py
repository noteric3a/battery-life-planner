"""A visiting guide over the player's existing board or measurement bench."""

from math import pi, sin

import pygame as pg

from battery_quest.island import island_dancer as dancer
from battery_quest.common.console import INK, MINT, WHITE
from battery_quest.island.island_art import DEEP, SEA, SUN, center, wrap
from battery_quest.island.island_story import shark_pose

ENTER, LEAVE = 0.68, 0.56
BUBBLE = pg.Rect(284, 593, 961, 163)


class HintVisit:
    """Keep the exact view that was on screen when the player requested help."""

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
        self.shade.set_alpha(round(73 * min(1, progress * 1.7)))
        c.screen.blit(self.shade, (0, 0))
        self.floor.set_alpha(round(255 * min(1, progress * 1.7)))
        c.screen.blit(self.floor, (0, 604))
        distance = round(285 * progress)
        x = distance - 151
        t = 0 if c.reduced_motion else self.age
        talking = (
            not walking and not c.reduced_motion and not self.paused and self.read < self.duration * 0.83
        )
        if self.guide == dancer.NAME:
            beat = distance / 95
            pose = dancer.POINT if talking else dancer.IDLE
            if walking:
                pose = dancer.STEP if beat % 1 < 0.5 else dancer.LEAP
            lift = round(15 * sin(pi * beat) ** 2) if walking else round(3 * sin(4 * t))
            image = dancer.sprite(pose, 211, not exiting)
        else:
            pose = shark_pose(t, distance * 1.6, walking, not exiting, talking)
            image = pg.transform.scale_by(pose, 2.4)
            lift = -9
        width = image.get_width() * 2 // 3
        pg.draw.ellipse(c.screen, "#061420", (x - width // 2, 748, width, 15))
        c.screen.blit(image, image.get_rect(midbottom=(x, 758 - lift)))
        if not walking:
            self.dialogue()

    def dialogue(self):
        """Keep the hint and its reading controls below the breadboard contacts."""
        c = self.c
        for extra, ink in ((6, DEEP), (3, "#d6934c"), (0, "#fff8df")):
            box = BUBBLE.inflate(2 * extra, 2 * extra)
            pg.draw.rect(c.screen, ink, box, border_radius=16)
            pg.draw.polygon(c.screen, ink, [(291, 628 - extra), (258 - extra, 650), (291, 669 + extra)])
        c.box((315, 570, 358, 44), DEEP)
        center(c, self.guide.upper(), (494, 592), 16, SUN, True)
        label = self.title
        if len(self.lines) > 1:
            label += f"    ·    {self.page + 1} / {len(self.lines)}"
        center(c, label, (1119, 615), 16, INK)
        wrap(c, self.lines[self.page], (319, 629, 892, 65), 22, INK, 5)
        c.button((319, 701, 112, 37), "Resume" if self.paused else "Pause", self.pause, SEA, WHITE)
        c.box((452, 717, 372, 6), "#e4d7b8")
        c.box((452, 717, round(372 * (1 - self.read / self.duration)), 6), "#1a8d7e")
        if self.page:
            c.button((896, 701, 115, 37), "<  Back", lambda: self.step(-1), SEA, WHITE)
        last = self.page == len(self.lines) - 1
        c.button((1028, 701, 182, 37), "Got it" if last else "Next  >", self.step, MINT, INK)
