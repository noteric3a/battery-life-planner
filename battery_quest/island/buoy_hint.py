"""Trace the shared parts of an actual Twin buoys fork without changing it."""

import pygame as pg

from battery_quest.common.console import GOLD, INK, MINT, RED, TILE, WHITE
from battery_quest.common.contact_motion import along, arc_lengths
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.guide_reaction import Reaction
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import measured_paths
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.practice_choice import choose


LANES = tuple(pg.Rect(346 + 303 * i, 475, 282, 53) for i in range(2))
LAMPS = tuple(pg.Rect(530, 170 + 164 * i, 220, 116) for i in range(2))
LEFT, RIGHT, Y = 171, 1109, 310
SPLIT, JOIN = 480, 800


def trace_at(game, target):
    """Only show a fork we can trace without guessing at hidden wire connections."""
    if game.number != 4 or game.pins.get("A2") != target:
        return
    # A jumper bypassing a resistor can end at A2 as well. In that case the
    # conducting paths omit the bypassed part, so keep the wire explanation.
    if game.circuit.fault_wire is not None:
        return
    nodes = game.circuit.nodes
    if nodes.get("A1") != nodes.get("A2") or nodes.get("K1") != nodes.get("K2"):
        return
    routes = measured_paths(game.circuit)
    if not routes or len(routes.lanes) != 2:
        return
    shared = routes.before + routes.after
    if not shared or not all(part.ohms for part in shared):
        return
    if all(len(lane) == 1 and lane[0].led for lane in routes.lanes):
        return BuoyTrace(routes)


class BuoyTrace:
    lines = (
        "Your buoys share both ends. Can you trace two different routes from + to −?",
        "Pick each buoy in turn. Which parts show up on both routes?",
        "It's fine to share the + and − strips. Which resistor protects each buoy?",
    )

    def __init__(self, routes):
        self.routes = routes
        self.lamps = sorted((lane[0] for lane in routes.lanes), key=lambda part: part.pins[0])
        self.lane = 0
        self.since = None

    def reply(self):
        a, k = self.lamps[self.lane].pins
        color = ("red", "green")[self.lane]
        return Reaction(f"The {color} route passes through {a} and {k}. Where do the two routes meet?", "?")

    def event(self, c, page, event):
        if page != 1 or (lane := choose(event, LANES, LAMPS)) is None:
            return False
        self.lane = lane
        self.since = c.animation_time
        c.press(LANES[lane].center)
        return True

    def draw(self, c, page, age):
        if page != 1:
            return False
        if self.since is None:
            self.since = c.animation_time
        elapsed = None if c.reduced_motion else c.animation_time - self.since
        c.box((97, 72, 1086, 488), DEEP, MINT)
        c.box((105, 80, 1070, 472), SEA, EDGE)
        c.text("Trace a buoy", 147, 109, 22, SUN, True)
        c.text("Follow the gold line. Both buoys stay connected.", 593, 104, 20, WHITE)
        c.box((142, 148, 996, 3), EDGE)
        self.paths(c, elapsed)
        for i, (part, rect) in enumerate(zip(self.lamps, LAMPS, strict=True)):
            active = i == self.lane
            if active or rect.collidepoint(c.pointer):
                pg.draw.rect(c.screen, GOLD if active else WHITE, rect, 2, border_radius=8)
            frame = capture_frame(elapsed) if active else 0
            sprite = pixel_part(part, (True, frame), 4)
            c.screen.blit(sprite, sprite.get_rect(center=rect.center))
            for pin, x in zip(part.pins, (rect.x + 32, rect.right - 32), strict=True):
                center(c, pin, (x, rect.centery - 31), 19, WHITE)
            label = ("[1] Red buoy", "[2] Green buoy")[i]
            c.game_button(LANES[i], label, None, GOLD if active else TILE, INK if active else WHITE)
        return True

    def paths(self, c, elapsed):
        """A moving cursor traces the selected route without switching the other lamp off."""
        for i in (1 - self.lane, self.lane):
            h = LAMPS[i].centery
            path = ((LEFT, Y), (SPLIT, Y), (SPLIT, h), (JOIN, h), (JOIN, Y), (RIGHT, Y))
            pg.draw.lines(c.screen, DEEP, False, path, 12)
            pg.draw.lines(c.screen, GOLD if i == self.lane else EDGE, False, path, 6)
        for x in (SPLIT, JOIN):
            c.box((x - 8, Y - 8, 17, 17), WHITE, DEEP)
        for x, sign, color in ((LEFT, "+", RED), (RIGHT, "−", FOAM)):
            pg.draw.circle(c.screen, color, (x, Y), 26)
            center(c, sign, (x, Y - 2), 30, INK)
        for parts, left, right in ((self.routes.before, LEFT + 30, SPLIT),
                                   (self.routes.after, JOIN, RIGHT - 30)):
            for i, part in enumerate(parts):
                x = left + round((right - left) * (i + .5) / len(parts))
                image = pixel_part(part, (), 2)
                c.screen.blit(image, image.get_rect(center=(x, Y)))
                center(c, f"{part.ohms:g} Ω", (x, Y - 42), 20, WHITE)
                center(c, " / ".join(part.pins), (x, Y + 41), 18, FOAM)
        if elapsed is not None:
            lengths = arc_lengths(path)
            _, (x, y) = along(path, lengths, 30 + (elapsed % 2.4) / 2.4 * (lengths[-1] - 60))
            pg.draw.circle(c.screen, INK, (x, y), 10)
            pg.draw.circle(c.screen, SUN, (x, y), 8)
            pg.draw.circle(c.screen, WHITE, (x, y), 4)
        y = LAMPS[self.lane].centery
        pg.draw.polygon(c.screen, WHITE, ((496, y - 11), (496, y + 11), (512, y)))
