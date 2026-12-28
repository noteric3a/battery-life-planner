"""Pier drawing samples must never take the place of a player's measurements."""

import os
import tempfile
import unittest
from dataclasses import replace
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, Console, font
from battery_quest.island.campaign import Campaign
from battery_quest.island.island_art import center
from battery_quest.island.island_circuit import Circuit, pin_holes
from battery_quest.island.island_lab_view import (
    BRIDGE_LINKS, BRIDGE_LOAD, BRIDGE_REFERENCE, TIDE_BRANCH, TIDE_WIRE, tide_readings,
)
from battery_quest.island.island_levels import resistance
from battery_quest.island.island_meter import Probe, lead_voltages, meter, sample
from tests.island.test_island import build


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

    def test_tide_wire_matches_the_repair_and_restores_both_parallel_paths(self):
        g = self.g
        g.begin(22)
        g.start_repair()
        before = g.snapshot(), g.reading, list(g.past)
        g.teach()
        g.draw()
        g.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=TIDE_WIRE.center, button=1))
        g.event(pg.event.Event(pg.KEYDOWN, key=pg.K_t, repeat=True))
        g.event(pg.event.Event(pg.KEYDOWN, key=pg.K_t, mod=pg.KMOD_CTRL))
        for fault, text in ((True, "1.67 V − 5 V = −3.33 V"), (False, "1 V − 5 V = −4 V")):
            if fault:
                g.event(pg.event.Event(pg.KEYDOWN, key=pg.K_v))
                source = g.circuit
            else:
                g.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=TIDE_BRANCH.center, button=1))
                plan = "+ R1, R2 T1, T2 M U1 S1, S2 U2 -"
                source = Circuit(g.level, g.pins, build(g.pins, plan))
            self.assertEqual(g.tide_bypass, fault)
            series, upper, m = tide_readings(fault)
            red, black = lead_voltages(source, g.lesson_probe)
            self.assertAlmostEqual(m, red[0])
            self.assertAlmostEqual(black[0], 5)
            self.assertAlmostEqual(series, (5 - red[0]) / 2)
            self.assertAlmostEqual(upper, red[0])
            with patch("battery_quest.island.island_lab_view.center", wraps=center) as labels:
                g.draw()
            rendered = [call.args[1] for call in labels.call_args_list]
            self.assertTrue(any(text in label for label in rendered))
            self.assertEqual(any("•   0 mA" in label for label in rendered), fault)
            self.assertEqual((g.snapshot(), g.reading, g.past), before)
            self.assertEqual((g.hints, g.measured), (0, 0))
        g.event(pg.event.Event(pg.KEYDOWN, key=pg.K_t))
        self.assertTrue(g.tide_bypass)
        g.back()
        g.teach()
        self.assertFalse(g.tide_bypass)

    def test_all_six_bridge_examples_match_the_circuit_solver(self):
        """Check exact readings at the taps and current leaving the left divider."""
        g = self.g
        g.begin(24)
        g.start_repair()
        g.teach()
        before = g.snapshot(), g.reading, list(g.past)

        def click(rect):
            g.draw()
            g.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=rect.center, button=1))

        for changed in (False, True):
            parts = list(g.level.modules)
            if changed:
                click(BRIDGE_LOAD)
                parts[1] = resistance("T1 T2", 10000)
            lesson = replace(g.level, modules=tuple(parts))
            pins = pin_holes(lesson, range(len(parts)))
            for index, suffix in enumerate((", R2 F1, U2 F2", ", R2 U2", "")):
                with self.subTest(changed=changed, index=index):
                    click(BRIDGE_LINKS[index])
                    plan = "+ R1 U1, T2 S2 -, R2 T1 M, U2 S1" + suffix
                    circuit = Circuit(lesson, pins, build(pins, plan))
                    left, right = lead_voltages(circuit, Probe("Across taps", "R2", "U2"))
                    current = ((5 - left[0]) / 1000 - left[0] / parts[1].ohms) * 1000
                    a, b, ma = g.bridge_example.readings()
                    self.assertAlmostEqual(a, left[0])
                    self.assertAlmostEqual(b, right[0])
                    self.assertAlmostEqual(ma, current)
                    if index == 1:
                        self.assertEqual(a, b)
                    for ground, reference in enumerate(("U2", "-")):
                        click(BRIDGE_REFERENCE[ground])
                        probe = Probe("Scale measurement", "R2", reference)
                        expected = sample(meter(circuit, probe), 0)
                        self.assertEqual(g.bridge_example.measure(a, b), expected)
                    self.assertEqual((g.snapshot(), g.reading, g.past), before)
                    self.assertEqual((g.measured, g.probe_index, g.hints), (0, 0, 0))

    def test_bridge_practice_has_its_own_keys_and_resets_on_reopen(self):
        g = self.g
        g.begin(24)
        g.teach()

        def key(name, mod=0, repeat=False):
            g.event(pg.event.Event(pg.KEYDOWN, key=name, mod=mod, repeat=repeat))

        key(pg.K_t)
        key(pg.K_t, repeat=True)
        key(pg.K_KP2)
        key(pg.K_3, mod=pg.KMOD_CTRL)
        key(pg.K_4)
        self.assertEqual((g.bridge_example.link, g.bridge_example.changed), (1, True))
        with patch("battery_quest.island.island_lab_view.center", wraps=center) as labels:
            g.draw()
        text = [call.args[1] for call in labels.call_args_list]
        self.assertIn("0.00 V", text)
        self.assertNotIn("-0.00 V", text)
        key(pg.K_g, mod=pg.KMOD_CTRL)
        self.assertFalse(g.bridge_example.ground)
        key(pg.K_g)
        self.assertTrue(g.bridge_example.ground)
        with patch("battery_quest.island.island_lab_view.center", wraps=center) as labels:
            g.draw()
        text = [call.args[1] for call in labels.call_args_list]
        self.assertIn("Left − 0 V", text)
        self.assertIn("4.23 V", text)
        key(pg.K_v)
        self.assertFalse(g.bridge_example.ground)
        key(pg.K_g)
        g.back()
        g.teach()
        self.assertEqual((g.bridge_example.link, g.bridge_example.changed, g.bridge_example.ground), (0, False, False))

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
