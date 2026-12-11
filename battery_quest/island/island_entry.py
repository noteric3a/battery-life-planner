"""A shared level preview and skippable pixel transition for the four campaign maps."""

import pygame as pg

from battery_quest.common.console import MUTED, SIZE, WHITE
from battery_quest.island import island_scenery as scenery
from battery_quest.island.island_art import DEEP, EDGE, SEA, SUN, center, wrap

DURATION = 0.86
CANCEL = pg.Rect(380, 468, 184, 46)
ENTER = pg.Rect(742, 452, 126, 82)


class LevelEntry:
    """Keep the current screen intact until the player accepts a destination."""

    def __init__(self, game, world, label, title, goal, action, verb):
        """Capture the exact stop and callback, including resume and replay actions."""
        self.game = game
        self.world = world
        self.coast = scenery.WORLD_COASTS[world]
        self.accent = self.coast.accent
        self.label = label
        self.title = title
        self.goal = goal
        self.action = action
        self.verb = verb
        self.elapsed = None
        game.c.targets.clear()

    def accept(self):
        """Close the preview and start the wipe, respecting either motion preference."""
        self.game.c.targets.clear()
        if self.game.start_voyage(self.world, self.enter):
            self.close()
            return
        self.elapsed = 0
        if self.game.c.reduced_motion or not self.game.settings.get("entry_animation", True):
            self.advance(DURATION)

    def close(self):
        """Release the overlay without leaving any clickable regions underneath it."""
        self.game.entry = None
        self.game.c.targets.clear()

    def advance(self, seconds):
        """Change scenes once, when the moving shutters completely cover the board."""
        if self.elapsed is None:
            return
        self.elapsed += seconds
        if self.elapsed >= DURATION / 2:
            self.enter()
        if self.elapsed >= DURATION:
            self.close()

    def enter(self):
        """Open the chosen stop once and save any build resumed by the transition."""
        if self.action is None:
            return
        action, self.action = self.action, None
        action()
        # Timer-driven entries bypass the normal event-based autosave.
        if self.game.mode in ("play", "story"):
            self.game.drafts.save(self.game)

    def event(self, event):
        """Consume modal input, allowing Escape to cancel and a tap to skip the wipe."""
        click = event.type == pg.MOUSEBUTTONDOWN and event.button == 1
        key = event.key if event.type == pg.KEYDOWN else None
        if self.elapsed is not None:
            if click or key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_SPACE, pg.K_ESCAPE):
                self.advance(DURATION)
        elif key == pg.K_ESCAPE:
            self.close()
        elif key in (pg.K_RETURN, pg.K_KP_ENTER):
            self.accept()
        elif click:
            self.game.c.hit(event.pos)

    def draw(self):
        """Replace the active targets with the preview, or block them during travel."""
        c = self.game.c
        c.targets.clear()
        if self.elapsed is not None:
            self.draw_wipe(c, self.elapsed / DURATION)
            return
        shade = pg.Surface(SIZE, pg.SRCALPHA)
        shade.fill((3, 12, 26, 183))
        c.screen.blit(shade, (0, 0))
        panel = pg.Rect(348, 233, 584, 318)
        c.box(panel.move(0, 8).inflate(10, 10), "#061320")
        c.box(panel, SEA, self.accent)
        c.box((348, 233, 584, 5), self.accent)
        c.text(self.coast.name.upper(), 380, 261, 15, self.accent, True)
        destination = "the tutorial" if self.label == "Tutorial" else self.label.lower()
        c.text(f"{self.verb} {destination}?", 380, 301, 21, WHITE, True)
        c.text(self.title, 380, 348, 20, SUN)
        wrap(c, self.goal, (380, 382, 520, 72), 17, MUTED, 3)
        c.button(CANCEL, "Cancel", self.close)
        self.draw_play(c)

    def draw_play(self, c):
        """Draw the triangular Play button with a forgiving hit area."""
        x, y = c.button_face(ENTER).center
        y -= 8
        triangle = ((x - 24, y - 24), (x - 24, y + 24), (x + 25, y))
        pg.draw.polygon(c.screen, "#061320", [(px, py + 4) for px, py in triangle])
        pg.draw.polygon(c.screen, self.accent, triangle)
        if ENTER.collidepoint(pg.mouse.get_pos()):
            pg.draw.polygon(c.screen, WHITE, triangle, 2)
        center(c, "Restart" if self.verb == "Restart" else "Play", (x, y + 36), 15, WHITE)
        c.targets.append((ENTER, self.accept))

    def draw_wipe(self, c, phase):
        """Send a spark along a trace as staggered pixel shutters close and reopen."""
        width, height = SIZE
        cover = min(1, min(phase, 1 - phase) / 0.36)
        scenery_image = scenery.seascape(self.coast)
        for i, y in enumerate(range(0, height, 28)):
            length = round(cover * (width + 128)) - (32, 64, 32, 0, 64, 96)[i % 6]
            if length <= 0:
                continue
            x = 0 if phase < 0.5 else width - length
            band = pg.Rect(x, y, length, 28).clip(c.screen.get_rect())
            c.screen.blit(scenery_image, band, band)
            c.box((length - 8 if phase < 0.5 else x, y, 8, 28), self.accent)
        if not 0.14 < phase < 0.86:
            return
        c.box((296, 301, 688, 182), DEEP, EDGE)
        center(c, f"{self.coast.name}   /   {self.label}", (640, 347), 17, self.accent)
        center(c, self.title, (640, 392), 21, WHITE, True)
        x = 420 + round((phase - 0.14) * 440 / 0.72)
        c.box((420, 440, 440, 4), EDGE)
        c.box((420, 440, x - 420, 4), self.accent)
        for node in range(420, 861, 110):
            c.box((node - 6, 436, 12, 12), self.accent if node <= x else EDGE)
        c.box((x - 8, 440, 16, 4), SUN)
        c.box((x - 2, 434, 4, 16), SUN)
        c.box((x - 3, 439, 6, 6), WHITE)
