"""Pier drawing samples must never take the place of a player's measurements."""

import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, Console, font
from battery_quest.island.campaign import Campaign
from battery_quest.island.island_art import center


class PierDrawingChecks(unittest.TestCase):
    """Keep sample diagrams independent of live instrument readings."""

    @classmethod
    def setUpClass(cls):
        """Create the shared surface for rendered lab diagram tests."""
        pg.init()
        font.cache_clear()
        cls.screen = pg.display.set_mode(SIZE)

    @classmethod
    def tearDownClass(cls):
        """Release cached fonts and close the lab display."""
        font.cache_clear()
        pg.quit()

    def setUp(self):
        """Give each illustration test a campaign with its own save directory."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.g = Campaign(Console(self.screen), temp.name, lambda: None)

    def test_mixer_holds_both_waves_without_changing_the_board(self):
        """Freeze both mixer signals without modifying the player's circuit."""
        g = self.g
        for reduced in (False, True):
            with self.subTest(reduced=reduced):
                g.c.reduced_motion = reduced
                g.begin(23)
                g.teach()
                before = g.snapshot()
                for x, source, output in ((800, "2.00", "2.33"), (971, "-2.00", "1.00")):
                    g.draw()
                    g.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(x, 242), button=1))
                    g.advance(2.5)
                    with patch("battery_quest.island.island_lab_view.center", wraps=center) as labels:
                        g.draw()
                    rendered = [call.args[1] for call in labels.call_args_list]
                    self.assertIn(f"W input   {source} V", rendered)
                    self.assertIn(f"M output   {output} V", rendered)
                    self.assertEqual(g.snapshot(), before)
                    self.assertEqual((g.measured, g.probe_index, g.hints), (0, 0, 0))
                    self.assertFalse(g.ready)
                g.back()
                g.teach()
                self.assertIsNone(g.lesson_probe.phase)

    def test_moving_the_reference_on_the_drawing_does_not_record_a_measurement(self):
        """Move a demo probe without earning measurement credit or spending a hint."""
        g = self.g
        g.begin(22)
        g.start_repair()
        g.teach()
        before = g.snapshot(), g.reading
        for x, result in ((899, "1 V − 5 V = −4 V"), (720, "1 V − 0 V = 1 V")):
            g.draw()
            g.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(x, 242), button=1))
            with patch("battery_quest.island.island_lab_view.center", wraps=center) as labels:
                g.draw()
            self.assertTrue(any(result in call.args[1] for call in labels.call_args_list))
            self.assertEqual((g.snapshot(), g.reading), before)
            self.assertEqual((g.measured, g.probe_index, g.hints), (0, 0, 0))

    def test_tide_sensor_labels_clear_the_parallel_connections(self):
        """Keep sensor labels clear of the neighboring parallel wires."""
        g = self.g
        g.begin(22)
        g.teach()
        with patch("battery_quest.island.island_lab_view.center", wraps=center) as labels:
            g.draw()
        for text, wire_x in (("M", 899), ("0 V", 1091)):
            call = next(call for call in labels.call_args_list if call.args[1] == text)
            _, _, (x, _), size, _ = call.args
            half_width = font(size).size(text)[0] / 2
            self.assertGreater(abs(x - wire_x) - half_width, 9)
