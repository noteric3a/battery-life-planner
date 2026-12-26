"""Read-only rulers on the unused lower strips of the five scope benches."""

from dataclasses import dataclass
from math import isclose

import pygame as pg

from battery_quest.common.console import GOLD, MINT, WHITE
from battery_quest.island.island_art import DEEP, FOAM, center
from battery_quest.meter_bay.bench_compare import LILAC
from battery_quest.meter_bay.bench_instruments import GRID, mark_voltage, scope_marks, scope_sample
from battery_quest.meter_bay.bench_meter import Reading
from battery_quest.meter_bay.bench_wave import AQUA, PAPER
from battery_quest.meter_bay.rooftop import EDGE, NIGHT, PANEL


DOCKED = pg.Rect(60, 414, 820, 131)
WIDE = pg.Rect(80, 414, 1120, 181)


@dataclass(frozen=True)
class ScopeNote:
    reading: Reading
    saved: Reading | None
    scale: float | None

    @classmethod
    def record(cls, s, reading):
        """Keep the full-precision samples even when the player hid the dashed reference."""
        if (s.logged and reading.amplitude and reading.frequency
                and all(name in "ABC" for name in s.rig.points)):
            return cls(reading, s.saved_signal, s.task.scale)

    @property
    def period(self):
        return 1000 / self.reading.frequency

    def draw(self, c, page, wide, age):
        box = WIDE if wide else DOCKED
        size = 32 if wide else 26
        c.box(box, NIGHT)
        c.box(box.inflate(-6, -6), PANEL, EDGE)
        progress = 1 if c.reduced_motion else min(1, max(0, (age - .17) / 1.15))
        if page == 2 and self.saved and self.saved.amplitude:
            self.compare(c, box, size, progress)
            return

        graph = pg.Rect(box.x + 20, box.y + 15, box.w * 22 // 100 * 2, box.h - 30)
        count = page == 2 and self.scale is not None and isclose(10 * self.scale, self.period)
        timing = page == 1
        middle = self.saved is not None and not self.saved.amplitude
        if count:
            # A separate gutter keeps the numbers clear of the trough.
            graph.height -= 27
        trace(c, graph, self.reading, self.period, progress, timing, count, middle and page == 2)

        # Put the calculation beside the picture. Leave space for the filter's
        # extra decimal place and for 2,000 Hz in both display sizes.
        r = self.reading
        if timing:
            rows = (("Frequency", FOAM), (f"{r.frequency:,g} Hz", WHITE))
            label, value = "Period", f"{self.period:g} ms"
        elif count:
            rows = (("10 squares", GOLD), (f"× {self.scale:g} ms", WHITE))
            label, value = "One cycle", f"{self.period:g} ms"
        elif page == 2:
            average = self.saved.value if middle else r.value
            rows = (("DC meter" if middle else "Average", LILAC), (f"{average:.2f} V", WHITE))
            label, value = "To the top", f"+{mark_voltage(r.amplitude)} V"
        else:
            high = "High   ?" if middle else f"High   {mark_voltage(r.value + r.amplitude)} V"
            rows = ((high, GOLD), (f"Low    {mark_voltage(r.value - r.amplitude)} V", AQUA))
            label, value = "Peak to peak", f"{2 * r.amplitude:.2f} V"
        mid, end = box.x + round(box.w * .607), box.x + round(box.w * .872)
        y, gap = box.centery, round(box.h * .17)
        for (line, ink), row in zip(rows, (y - gap, y + gap), strict=True):
            center(c, line, (mid, row), size, ink)
        c.box((box.x + 3 * box.w // 4, box.y + 19, 3, box.h - 38), EDGE)
        center(c, label, (end, y - gap), size, FOAM)
        center(c, value, (end, y + gap), size + 10, MINT)

    def compare(self, c, box, size, progress):
        """Compare voltage ranges, never the times of peaks at different frequencies."""
        saved, live = self.saved, self.reading
        same = saved.frequency == live.frequency
        left, width = box.x + box.w // 4, box.w // 2
        for i, (sample, ink) in enumerate(((saved, LILAC), (live, MINT))):
            name = ("Input A", "Tap B")[i] if same else f"{sample.frequency:,g} Hz"
            y = box.centery + (2 * i - 1) * box.h // 5
            center(c, name, (box.x + box.w // 8, y), size + 2, ink)
            center(c, f"{2 * sample.amplitude:.2f} Vpp", (box.right - box.w // 8, y), size + 2, WHITE)
            # A common 0–4 V swing scale. The complete length is visible from frame one.
            band = pg.Rect(left, y - 14, width, 28)
            c.box(band, NIGHT)
            span = round(width * 2 * sample.amplitude / 4)
            c.box((left, y - 12, span, 24), ink)
            if not i:
                for x in range(left + 8, left + span - 3, 14):
                    c.box((x, y - 12, 4, 24), "#936bb4")
            for n in range(1, 4):
                c.box((left + round(n * width / 4) - 2, y - 14, 4, 28), DEEP)
            if progress < 1:
                c.box((left + round(progress * span) - 2, y - 14, 4, 28), WHITE)


def trace(c, graph, reading, period, progress, timing, count, average):
    """Magnify one or two full cycles at the recorded phase, on a fixed 0 to 5 V grid."""
    scale = period * (2 if timing else 1) / 10
    c.box(graph, PAPER, EDGE)

    def row(volts):
        return graph.bottom - round(volts * graph.h / 5)

    for n in range(1, 10):
        x = graph.x + round(n * graph.w / 10)
        c.box((x - 1, graph.top, 2, graph.h), EDGE)
    for n in range(1, 5):
        c.box((graph.left, row(n), graph.w, 2), EDGE)
    if average:
        for x in range(graph.x, graph.right - 6, 14):
            c.box((x, row(reading.value) - 2, 8, 4), LILAC)
    points = [(graph.x + dx, row(scope_sample(reading, scale, dx * GRID.w / graph.w)[1]))
              for dx in range(graph.w + 1)]
    pg.draw.lines(c.screen, MINT, False, points, 4)
    high, low = scope_marks(reading, scale)
    start = round(high.ms * graph.w / (10 * scale))
    top, bottom = row(high.volts), row(low.volts)
    if count:
        for i in range(10):
            x = graph.x + round(i * graph.w / 10)
            ink = GOLD if i < 10 * progress else FOAM
            center(c, i + 1, (x + graph.w // 20, graph.bottom + 17), 26, ink)
        return
    if timing:
        stop = start + graph.w // 2
        # The divider output falls to 0.25 V. Keep the bracket below the grid
        # so the highlighted trough never touches its time ruler.
        x1, x2, y = graph.x + start, graph.x + stop, graph.bottom + 6
        for x in (x1, x2):
            for h in range(top, y - 6, 10):
                c.box((x - 1, h, 3, 5), GOLD)
        pg.draw.lines(c.screen, GOLD, False, [(x1, y - 8), (x1, y), (x2, y), (x2, y - 8)], 4)
        end = start + round((stop - start) * progress)
        if end > start:
            pg.draw.lines(c.screen, GOLD, False, points[start:end + 1], 5)
        if progress < 1:
            pg.draw.circle(c.screen, WHITE, points[end], 7)
        marks = ((start, top, GOLD), (stop, top, GOLD))
    else:
        stop = round(low.ms * graph.w / (10 * scale))
        if average:
            bottom = row(reading.value)
        x = graph.right - 7
        marks = ((start, top, GOLD),) if average else ((start, top, GOLD), (stop, bottom, AQUA))
        for dx, y, _ in marks:
            for u in range(graph.left + dx, x - 5, 12):
                c.box((u, y - 1, 6, 3), WHITE)
        pg.draw.line(c.screen, WHITE, (x, top), (x, bottom), 3)
        for y, dy in ((top, 9), (bottom, -9)):
            pg.draw.polygon(c.screen, WHITE, ((x, y), (x - 6, y + dy), (x + 6, y + dy)))
        if progress < 1:
            c.box((x - 7, bottom - round((bottom - top) * progress) - 3, 15, 6), GOLD)
    for dx, y, ink in marks:
        point = graph.x + dx, y
        pg.draw.circle(c.screen, NIGHT, point, 10)
        pg.draw.circle(c.screen, ink, point, 8, 4)
