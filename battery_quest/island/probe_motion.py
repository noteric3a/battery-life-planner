"""Short, independent paths for the two voltmeter probes."""

import pygame as pg

from battery_quest.island.island_art import DEEP


TIP_COLORS = ("#c33731", "#202536")


class ProbeTravel:
    """Carry only the + and − marks. The live reading and hit tests use the new holes."""

    def __init__(self):
        self.flights = {}

    def paths(self, before, after, now):
        """Redirect a tip from where it is visible, even on two quick swaps."""
        for i in (0, 1):
            start, end = before[i], after[i]
            if start == end:
                continue
            if i in self.flights:
                start = self.position(i, now) or start
            if start is None or end is None or start == end:
                self.flights.pop(i, None)
                continue
            a, b = pg.Vector2(start), pg.Vector2(end)
            delta = b - a
            length = delta.length()
            # A reverse trip bends the other way, separating both tips during a swap.
            bend = pg.Vector2(delta.y, -delta.x) * (min(30, 11 + length * .09) / length)
            self.flights[i] = now, min(.42, .21 + length / 1800), a, b, bend

    def position(self, i, now):
        start, duration, a, b, bend = self.flights[i]
        t = (now - start) / duration
        if not 0 <= t < 1:
            return None
        t = t * t * (3 - 2 * t)
        return a.lerp(b, t) + bend * (4 * t * (1 - t))

    def draw(self, screen, now):
        for i in tuple(self.flights):
            pos = self.position(i, now)
            if pos is None:
                del self.flights[i]
                continue
            for delay, size in ((.048, 3), (.025, 5)):
                dot = self.position(i, now - delay)
                if dot is not None:
                    x, y = round(dot.x), round(dot.y)
                    screen.fill(TIP_COLORS[i], (x - size // 2, y - size // 2, size, size))
            x, y = round(pos.x), round(pos.y)
            for radius, color in ((10, DEEP), (9, "#fff7dc"), (7, TIP_COLORS[i])):
                screen.fill(color, (x - radius, y - radius + 3, radius * 2 + 1, radius * 2 - 5))
                screen.fill(color, (x - radius + 3, y - radius, radius * 2 - 5, radius * 2 + 1))
            screen.fill("white", (x - 4, y - 1, 9, 3))
            if i == 0:
                screen.fill("white", (x - 1, y - 4, 3, 9))
