"""First-time welcomes and short return crossings between the campaign worlds."""

import json
from functools import cache
from math import sin

import pygame as pg

from battery_quest.common.console import INK, SIZE, WHITE
from battery_quest.common.speech import dim_scene, visible_letters
from battery_quest.island import island_dancer as dancer
from battery_quest.island import island_elephant as elephant
from battery_quest.island.island_art import DEEP, SUN, wrap
from battery_quest.island.island_scenery import WORLD_COASTS
from battery_quest.island.island_story import backdrop, cue_expression
from battery_quest.island.island_victory import harbor
from battery_quest.meter_bay import rooftop, triple_t

CROSSING_TIME = 1.65
WELCOME_TIME = 3.8
RETURN_TIME = 0.95
SKIP = pg.Rect(1083, 33, 142, 45)
CONTINUE = pg.Rect(597, 610, 177, 43)
HOSTS = {
    1: (elephant, "I thought of a test on the ferry. One button, one light. Want to see if I’m right?"),
    2: (dancer, "The stage is ready. I shall call the first cue, and the lights will learn their places. Shall we begin?"),
    3: (triple_t, "Meter’s on the bench. I’ll start in V and check the supply. Bring a chair."),
}


def read_arrivals(path):
    """Read the list of welcomes this player has already seen or skipped."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return set()
    return {n for n in data if type(n) is int and n in HOSTS} if isinstance(data, list) else set()


@cache
def sailboat(accent):
    """Draw a wooden ferry with two sails and the destination's pennant."""
    boat = pg.Surface((76, 62), pg.SRCALPHA)
    outline = "#111a2e"
    pg.draw.polygon(boat, outline, [(9, 43), (75, 43), (61, 58), (18, 58), (13, 53)])
    pg.draw.polygon(boat, "#9f583c", [(12, 45), (71, 45), (59, 55), (19, 55)])
    boat.fill("#eabb78", (13, 45, 54, 2))
    boat.fill("#d48148", (16, 49, 46, 2))
    boat.fill(outline, (35, 5, 4, 40))
    boat.fill("#b48960", (37, 8, 2, 35))
    pg.draw.polygon(boat, outline, [(11, 41), (33, 10), (35, 41)])
    pg.draw.polygon(boat, "#f9e0ac", [(15, 39), (32, 16), (33, 39)])
    pg.draw.polygon(boat, "#f3aa79", [(21, 34), (33, 33), (33, 39), (17, 39)])
    pg.draw.polygon(boat, outline, [(39, 12), (63, 41), (39, 41)])
    pg.draw.polygon(boat, accent, [(41, 16), (59, 39), (41, 39)])
    pg.draw.polygon(boat, "#fff1c5", [(41, 18), (45, 23), (43, 34), (41, 36)])
    pg.draw.polygon(boat, accent, [(38, 5), (56, 5), (50, 9), (38, 11)])
    for x in (27, 45):
        boat.fill(outline, (x, 49, 5, 4))
        boat.fill("#ffe29f", (x + 1, 50, 3, 2))
    return boat


def sailing_frame(c, fraction, coast):
    """Sweep the ferry out of the harbor, with stepped spray behind the hull."""
    frame = harbor().copy()
    boat = sailboat(coast.accent)
    x = round(15 + 233 * (fraction * (2 - fraction)))
    deck = 193 + round(2 * sin(22 * fraction))
    for i in range(9):
        gap = i * 4 + round(9 * fraction) % 4
        y = deck - 8 + (i * 5) % 10
        frame.fill("#3e98ba", (x - gap - 2, y, 12 - i, 2))
        if i < 5:
            frame.fill("#c9eddd", (x - gap, y, 5 - i // 2, 1))
    for i in range(21):
        y = 162 + (i * 5) % 33
        phase = int(fraction * (8 + y % 16))
        frame.fill("#478eab", ((73 * i - phase) % 320, y, 3 + i % 7, 1))
    frame.blit(boat, (x, deck - boat.get_height()))
    pg.transform.scale(frame, SIZE, c.screen)


class Voyage:
    """Play the first crossing and welcome, or a brief ferry ride on repeat visits."""

    def __init__(self, game, world, after):
        """Choose the destination and remember which screen to open when the boat docks."""
        self.game = game
        self.world = world
        self.coast = WORLD_COASTS[world]
        self.after = after
        self.first = world in HOSTS and world not in game.arrivals
        self.duration = CROSSING_TIME + WELCOME_TIME if self.first else RETURN_TIME
        self.elapsed = CROSSING_TIME if game.c.reduced_motion else 0.0

    def advance(self, seconds):
        """Finish the ride automatically and leave a still welcome readable on request."""
        if self.game.c.reduced_motion:
            return
        self.elapsed += seconds
        if self.elapsed >= self.duration:
            self.finish()

    def finish(self):
        """Treat Skip as a completed welcome and land exactly once."""
        game = self.game
        if game.travel is not self:
            return
        game.travel = None
        if self.first:
            game.remember_arrival(self.world)
        game.c.targets.clear()
        self.after()

    def event(self, event):
        """Route only travel controls while the map or result is covered."""
        if event.type == pg.KEYDOWN and event.key in (pg.K_ESCAPE, pg.K_SPACE, pg.K_RETURN, pg.K_KP_ENTER):
            self.finish()
        elif event.type == pg.MOUSEBUTTONDOWN and event.button == 1:
            self.game.c.hit(event.pos)

    def draw(self):
        """Show the voyage first and the local guide after arriving at a new world."""
        c = self.game.c
        if self.first and self.elapsed >= CROSSING_TIME:
            self.welcome(c)
        else:
            leg_time = CROSSING_TIME if self.first else RETURN_TIME
            sailing_frame(c, min(1, self.elapsed / leg_time), self.coast)
            c.box((43, 33, 666, 112), DEEP, self.coast.accent)
            c.text("FERRY TO", 71, 52, 17, self.coast.accent, True)
            c.text(self.coast.name.upper(), 71, 88, 26, SUN, True)
        c.button(SKIP, "Skip   >", self.finish)

    def welcome(self, c):
        """Meet the destination's guide without covering the character or scenery."""
        image = rooftop.skyline(SIZE) if self.world == 3 else backdrop(self.world)
        c.screen.blit(image, (0, 0))
        dim_scene(c)
        age = self.elapsed - CROSSING_TIME
        progress = 1 if c.reduced_motion else min(1, age / 0.9)
        distance = round(484 * progress)
        host, words = HOSTS[self.world]
        x = 1504 - distance
        expression = cue_expression(max(0, age - 0.9), pleased=True) if progress == 1 else None
        pose, lift = host.hint_pose(
            0 if c.reduced_motion else age, distance, progress < 1, False, not c.reduced_motion,
            expression=expression,
        )
        pose = pg.transform.scale_by(pose, 254 / pose.get_height())
        width = pose.get_width() * 2 // 3
        pg.draw.ellipse(c.screen, "#061420", (x - width // 2, 642, width, 18))
        c.screen.blit(pose, pose.get_rect(midbottom=(x, 655 - lift)))
        c.box((43, 33, 666, 70), DEEP, self.coast.accent)
        c.text(self.coast.name.upper(), 71, 56, 25, SUN, True)
        bounds = pg.Rect(50, 456, 749, 202)
        tail = [(795, 516), (795, 549), (835, 548)]
        pg.draw.polygon(c.screen, self.coast.accent, tail)
        c.box(bounds, DEEP, self.coast.accent)
        c.box((bounds.x, bounds.y, bounds.w, 4), self.coast.accent)
        c.text(host.NAME.upper(), 78, 484, 16, self.coast.accent, True)
        wrap(c, words, (78, 530, 665, 69), 22, WHITE, visible=visible_letters(c, words, age - 0.9))
        c.button(CONTINUE, "Continue   >", self.finish, self.coast.accent, INK)
