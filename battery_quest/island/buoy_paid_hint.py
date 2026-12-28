"""Show which Twin Buoys paths actually give each lamp its own resistor."""

from dataclasses import dataclass

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.fixtures import capture_frame
from battery_quest.island.island_art import DEEP, EDGE, FOAM, SEA, SUN, center
from battery_quest.island.island_branches import miniature
from battery_quest.island.island_flow import lamp_routes
from battery_quest.island.island_parts import pixel_part
from battery_quest.island.island_polarity import supply
from battery_quest.island.island_pulse import YELLOW, pulse


COLORS = ("red", "green")
CHECK = "Check circuit marks the issue. Explain gives free help at that spot."


def dedicated_path(circuit, lamp, routes):
    """A dedicated path has one buoy, one resistor and a separate middle junction."""
    matches = [path for path in routes if lamp in path]
    if len(matches) != 1 or len(matches[0]) != 2:
        return ()
    path = matches[0]
    first, second = path
    joint = {circuit.nodes[p] for p in first.pins} & {circuit.nodes[p] for p in second.pins}
    if (any(part.ohms for part in path) and len(joint) == 1
            and circuit.pin_counts[next(iter(joint))] == 2):
        return path
    return ()


def buoy_hint(game, number):
    """Keep the same two pages while showing the player's actual branch progress."""
    circuit = game.circuit
    lamps = tuple(part for part in circuit.lesson.modules if part.led)
    if circuit.short:
        return BuoyHint(("The power rails are joined directly. Trace them before adding a wire.", CHECK))
    if circuit.bare_leds:
        names = [color for lamp, color in zip(lamps, COLORS, strict=True) if lamp.pins[0] in circuit.bare_leds]
        lamps_at_risk = f"the {names[0]} buoy" if len(names) == 1 else "both buoys"
        return BuoyHint((f"There’s a path to {lamps_at_risk} that skips a resistor.", CHECK))
    if circuit.reversed_led:
        color = COLORS[lamps.index(circuit.reversed_led)]
        return BuoyHint((f"The {color} buoy is backwards. Look for the + and − on its legs.", CHECK))
    if game.moving_wire:
        return BuoyHint((
            "You’re holding a wire end. Finish the move to see how each route changes.",
            "On the board, Esc cancels the move and puts that end back.",
        ))

    routes = lamp_routes(circuit)
    paths = tuple(dedicated_path(circuit, part, routes) for part in lamps)
    mounted = tuple(part in circuit.parts for part in lamps)
    lit = tuple(part.pins[0] in circuit.lit for part in lamps)
    installing = len(circuit.parts) < len(circuit.lesson.modules)
    can_finish = not installing and circuit.open_groups(circuit.nodes) is not None
    if installing:
        lines = ("Place both buoys and their two striped resistors.",
                 "One resistor belongs in each path. Either resistor can go with either buoy.")
    elif not circuit.error:
        lines = ("Both buoys have their own working paths.",
                 "Each path uses its own resistor. Choose Check circuit when you’re ready.")
    elif any(paths):
        working = 0 if paths[0] else 1
        color, other = COLORS[working], COLORS[1 - working]
        clue = (f"Find an open end on the {other} buoy’s path. Where does its route stop?" if number == 2
                else "Each buoy needs one resistor. The two branches can use the same power rails.")
        if not can_finish:
            clue = f"Check the {other} path for a connection that needs to be separate."
        lines = f"The {color} buoy has its own working path.", clue
    elif all(lit):
        lines = ("Both buoys light. They share a path or a resistor.",
                 "Follow each route from rail to rail. Where do they share more than the rails?")
    elif any(lit):
        color = COLORS[0 if lit[0] else 1]
        lines = (f"The {color} buoy lights. It needs a separate path with one resistor.",
                 "Trace the lit buoy’s path. How many resistors does it use?")
    elif not can_finish:
        lines = ("Trace both paths. Do they enter each buoy at + and leave at −?", CHECK)
    else:
        lines = (circuit.lesson.hints[number - 1],
                 "Follow one path at a time. Where does the path stop before it reaches the other rail?")
    return BuoyHint(lines, lamps, paths, mounted, lit)


@dataclass(frozen=True)
class BuoyHint:
    lines: tuple
    lamps: tuple = ()
    paths: tuple = ((), ())
    mounted: tuple = ()
    lit: tuple = ()
    joined = None

    @property
    def protected(self):
        return tuple(bool(path) for path in self.paths)

    @staticmethod
    def event(c, page, event):
        return False

    def draw(self, c, page, age):
        if page != 1 or not self.lamps:
            return False
        c.box((136, 100, 1008, 447), DEEP, MINT)
        c.box((144, 108, 992, 431), SEA, EDGE)
        center(c, "Buoy paths", (640, 153), 34, SUN, True)
        for x, color, lamp, path, lit, mounted in zip(
                (393, 887), COLORS, self.lamps, self.paths, self.lit, self.mounted, strict=True):
            c.box((x - 233, 194, 466, 326), DEEP, MINT if path else EDGE)
            center(c, f"{color.title()} buoy", (x, 233), 32, WHITE, True)
            if path:
                self.draw_path(c, x, path, age)
                status = "Own resistor · Working"
            else:
                art = pixel_part(lamp, (lit, 0), 4)
                c.screen.blit(art, art.get_rect(center=(x, 348)))
                status = "In Parts" if not mounted else "Needs a path"
                if lit:
                    status = "Lit · Shared path" if all(self.lit) else "Lit · Check path"
            center(c, status, (x, 475), 27, MINT if path else GOLD if lit else FOAM)
        return True

    @staticmethod
    def draw_path(c, x, path, age):
        """Follow a working branch in the order it actually uses on the board."""
        y = 347
        left, right = x - 177, x + 177
        pg.draw.line(c.screen, YELLOW, (left, y), (right, y), 5)
        elapsed = age % 2.8
        pulse(c.screen, ((left + 29, y), (right - 29, y)), elapsed / 2.3, steady=c.reduced_motion)
        for part, center_x in zip(path, (x - 63, x + 63), strict=True):
            if part.ohms:
                art = pg.transform.scale_by(miniature(part, True, False), 2)
                center(c, f"{part.ohms:g} Ω", (center_x, y + 43), 24, WHITE)
            else:
                frame = capture_frame(None if c.reduced_motion else age)
                art = pixel_part(part, (True, frame), 3)
            c.screen.blit(art, art.get_rect(center=(center_x, y)))
        supply(c, left, y, True)
        supply(c, right, y, False)
