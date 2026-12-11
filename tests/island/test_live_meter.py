"""Exercise the two meter displays against live breadboard and lesson changes."""

import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, Console, font
from battery_quest.island.campaign import Campaign
from battery_quest.island.island_gauges import instrument, measurement
from battery_quest.island.island_parts import icon
from tests.island.test_island import BUILDS, build


class MeterDisplayChecks(unittest.TestCase):
    """Check that the component, the large display and the trace agree."""

    @classmethod
    def setUpClass(cls):
        """Provide a display format for sprites and clean up session-bound fonts."""
        pg.init()
        font.cache_clear()
        cls.screen = pg.display.set_mode(SIZE)
        cls.addClassCleanup(pg.quit)
        cls.addClassCleanup(font.cache_clear)

    def setUp(self):
        """Keep campaign data isolated from player saves."""
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.g = Campaign(Console(self.screen), directory.name, lambda: None)

    def wire(self, plan):
        """Connect named nets using real board holes and update the circuit model."""
        self.g.wires = dict.fromkeys(build(self.g.pins, plan), "auto")
        self.g.update()

    def test_meter_distinguishes_floating_zero_short_and_midpoint(self):
        """Require a different LCD face for each state without corrupting the sprite cache."""
        g = self.g
        g.begin(5)
        self.assertEqual(measurement(g)[0], "Place the meter")
        g.place_all()
        meter = next(m for m in g.level.modules if m.label == "Meter")
        faces = {}
        for plan, expected in (
            ("", "OPEN"),
            ("M -", "0.00 V"),
            ("M +", "5.00 V"),
            ("+ -", "SHORT"),
            (BUILDS[5], "2.50 V"),
            ("", "OPEN"),
        ):
            if plan:
                self.wire(plan)
            else:
                g.wires.clear()
                g.update()
            self.assertEqual(measurement(g)[2], expected)
            face = icon(g, meter, 2)
            pixels = pg.image.tobytes(face.subsurface((18, 6, 54, 24)), "RGB")
            self.assertEqual(faces.setdefault(expected, pixels), pixels)
        self.assertEqual(len(set(faces.values())), 5)

    def test_probe_polarity_and_reset(self):
        """Show the sign of a manual measurement and restore M on exit."""
        g = self.g
        g.begin(5)
        g.place_all()
        self.wire(BUILDS[5])
        g.toggle_meter()
        self.assertEqual(measurement(g)[0], "Place the red probe")
        g.touch_meter(g.pins["M"])
        self.assertEqual(measurement(g)[0], "Place the black probe")
        g.touch_meter(g.pins["+"])
        self.assertEqual(measurement(g)[2], "-2.50 V")
        g.toggle_meter()
        self.assertEqual(measurement(g)[2], "2.50 V")

    def test_wave_holds_during_trace_and_reduced_motion(self):
        """A voltage trace must never show a number from a later wave instant."""
        g = self.g
        g.begin(23)
        g.place_all()
        self.wire(BUILDS[23])
        g.time = 1
        self.assertEqual(measurement(g)[2], "2.33 V")
        g.check()
        g.advance(0.8)
        self.assertEqual(measurement(g)[2], "2.33 V")
        g.stop_check()
        g.c.reduced_motion = True
        self.assertEqual(measurement(g)[2], "1.67 V")
        g.move_probes()
        self.assertEqual(measurement(g)[2], "2.33 V")
        g.move_probes()
        self.assertEqual(measurement(g)[2], "1.00 V")

    def test_tapping_lower_resistor_changes_reading_without_touching_build(self):
        """Exercise both the resistor hitbox and the larger accessibility button."""
        g = self.g
        g.begin(5)
        g.place_all()
        self.wire(BUILDS[5])
        g.teach()
        with patch("battery_quest.island.island_guide.instrument", wraps=instrument) as face:
            for tap, expected in (((721, 442), "2.50 V"), ((680, 517), "3.33 V"), (None, "2.50 V")):
                g.draw()
                self.assertEqual(face.call_args.args[4], expected)
                if tap:
                    g.c.hit(tap)
        self.assertEqual(measurement(g)[2], "2.50 V")
