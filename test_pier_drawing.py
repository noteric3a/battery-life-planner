"""Pier drawing samples must never take the place of a player's measurements."""

import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from campaign import Campaign
from console import SIZE, Console, font
from island_art import center


class PierDrawingChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        font.cache_clear()
        cls.screen = pg.display.set_mode(SIZE)

    @classmethod
    def tearDownClass(cls):
        font.cache_clear()
        pg.quit()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.g = Campaign(Console(self.screen), temp.name, lambda: None)

    def test_mixer_holds_both_waves_without_changing_the_board(self):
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
                    with patch("island_lab_view.center", wraps=center) as labels:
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
        g = self.g
        g.begin(22)
        g.start_repair()
        g.teach()
        before = g.snapshot(), g.reading
        for x, result in ((899, "1 V − 5 V = −4 V"), (720, "1 V − 0 V = 1 V")):
            g.draw()
            g.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(x, 242), button=1))
            with patch("island_lab_view.center", wraps=center) as labels:
                g.draw()
            self.assertTrue(any(result in call.args[1] for call in labels.call_args_list))
            self.assertEqual((g.snapshot(), g.reading), before)
            self.assertEqual((g.measured, g.probe_index, g.hints), (0, 0, 0))

    def test_tide_sensor_labels_clear_the_parallel_connections(self):
        g = self.g
        g.begin(22)
        g.teach()
        with patch("island_lab_view.center", wraps=center) as labels:
            g.draw()
        for text, wire_x in (("M", 899), ("0 V", 1091)):
            call = next(call for call in labels.call_args_list if call.args[1] == text)
            _, _, (x, _), size, _ = call.args
            half_width = font(size).size(text)[0] / 2
            self.assertGreater(abs(x - wire_x) - half_width, 9)
