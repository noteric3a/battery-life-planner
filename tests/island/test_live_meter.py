"""Exercise the two meter displays against live breadboard and lesson changes."""

import os
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, Console, font
from battery_quest.common.wiring import TOP_MINUS, hole
from battery_quest.island.campaign import Campaign
from battery_quest.island.island_check import draw_checklist
from battery_quest.island.island_gauges import instrument, measurement
from battery_quest.island.island_labs import ALL_LEVELS
from battery_quest.island.island_meter import divider_drops
from battery_quest.island.island_monitor import station_data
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

    def test_resistor_drops_distinguish_open_bypassed_and_repaired_tide_sensor(self):
        g = self.g
        g.begin(22)
        g.start_repair()
        drops = divider_drops(g.circuit)
        self.assertEqual(drops["S1", "S2"], 0)
        self.assertAlmostEqual(drops["R1", "R2"], 5 / 3)
        self.wire("+ R1, R2 T1, T2 U1 M, U2 -")
        self.assertIsNone(divider_drops(g.circuit)["S1", "S2"])
        self.wire(BUILDS[22])
        for pin, value in zip("RTUS", (2, 2, 1, 1)):
            self.assertAlmostEqual(divider_drops(g.circuit)[pin + "1", pin + "2"], value)
        self.wire(BUILDS[22] + ", + -")
        self.assertEqual(divider_drops(g.circuit), {})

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

    def test_jetty_ruler_tracks_the_measured_tap_and_rejects_a_short(self):
        g = self.g
        g.begin(5)
        g.place_all()
        for plan, height, text in (("M -", 0, "0.00 V"), ("M +", 10, "5.00 V"), (BUILDS[5], 5, "2.50 V")):
            self.wire(plan)
            self.assertEqual(station_data(g), ((height, 5), (("M", text), ("Goal", "2.50 V"))))
        self.wire("+ -")
        self.assertEqual(station_data(g)[1][0], ("Supply", "SHORT"))

    def test_station_compares_live_leads_without_changing_its_reference(self):
        g = self.g
        for n, expected in ((22, (2, 2)), (24, (5, 5)), (25, (5, 5))):
            g.begin(n)
            g.place_all()
            self.wire(BUILDS[n])
            g.toggle_meter()
            g.touch_meter(g.pins["+"])
            g.touch_meter(hole(0, 28, 9))
            self.assertEqual(station_data(g), (expected, (("Red", "5.00 V"), ("Black", "OPEN"))))
            g.move_tip(1)
            g.touch_meter(g.pins["M"])
            g.swap_tips()
            text = "1.00 V" if n == 22 else "2.50 V"
            self.assertEqual(station_data(g), (expected, (("Red", text), ("Black", "5.00 V"))))
            self.assertEqual(measurement(g)[2], "-4.00 V" if n == 22 else "-2.50 V")

    def test_single_red_tip_displays_its_voltage_without_faking_a_reading(self):
        g = self.g
        for n, pin, text in ((5, "M", "2.50 V"), (22, "M", "1.00 V"),
                             (24, "F1", "2.50 V"), (25, "Z", "-5.00 V")):
            with self.subTest(number=n):
                g.begin(n)
                g.place_all()
                self.wire(BUILDS[n])
                g.toggle_meter()
                g.touch_meter(g.pins[pin])
                self.assertEqual(station_data(g)[1], (("Red", text), ("Black", "Next")))
                self.assertEqual(measurement(g), ("Place the black probe", None, "—"))
                g.clear_tips()
                g.touch_meter(hole(0, 1, 10))
                self.assertTrue(g.red_open)
                self.assertEqual(station_data(g)[1], (("Red", "OPEN"), ("Black", "—")))
                self.assertIn("OPEN", measurement(g)[0])
                self.assertIn("Clear tips", g.speech())
                self.assertIn("Red has no supply at B1 bottom +", g.speech())
                self.assertIsNone(g.manual_reading)
                self.assertEqual(g.measured, 0)

    def test_equal_voltages_do_not_imply_a_bridge_bypass(self):
        g = self.g
        g.begin(24)
        g.start_repair()
        self.assertTrue(g.bridge_bypass)
        self.assertAlmostEqual(g.reading[0], 2.5)
        g.place_all()
        self.assertIn("2.50 V", g.speech())
        g.toggle_meter()
        for pin in ("R2", "U2"):
            g.touch_meter(g.pins[pin])
        self.assertAlmostEqual(g.manual_reading[0], 0)
        self.assertIn("bypass", g.speech())
        self.assertFalse(g.ready)
        g.toggle_meter()
        self.wire("+ R2 U2, T1 S1 -, R1 T2 M, U1 S2, T2 U1")
        self.assertTrue(g.bridge_bypass)
        for groups in ALL_LEVELS[24].networks:
            self.wire(", ".join(" ".join(net) for net in groups))
            self.assertFalse(g.bridge_bypass)
            self.assertAlmostEqual(g.reading[0], 2.5)

    def test_checklist_keeps_values_and_units_on_the_same_line(self):
        g = self.g
        g.begin(24)
        with patch.object(g.c, "text", wraps=g.c.text) as output:
            draw_checklist(g)
        lines = [call.args[0] for call in output.call_args_list if call.args[1] == 58]
        self.assertEqual(" ".join(lines), "Goal · " + g.level.goal)
        self.assertEqual(sum(line.count("10 kΩ") for line in lines), 2)
        self.assertTrue(any("330 Ω" in line for line in lines))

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

    def test_open_meter_identifies_the_floating_tip_before_the_other_wrong_tip(self):
        """Keep the named tip, move control and electrical reading in agreement."""
        g = self.g
        g.begin(24)
        g.place_all()
        self.wire(BUILDS[24])
        g.toggle_meter()
        g.touch_meter(g.pins["+"])
        g.set_page(1)
        loose = hole(1, 4, TOP_MINUS)
        g.touch_meter(loose)
        for name in ("Black", "Red"):
            self.assertEqual(measurement(g), (f"{name} probe", None, "OPEN"))
            self.assertEqual(g.meter_instruction().control, f"Move {name.lower()}")
            self.assertIn("B2 top −", g.meter_instruction().text)
            g.swap_tips()
        g.move_tip(1)
        g.set_page(0)
        g.touch_meter(g.pins["F2"])
        self.assertEqual(measurement(g)[2], "2.50 V")
        self.assertEqual(g.meter_instruction().control, "Move red")
        g.move_tip(0)
        g.touch_meter(g.pins["F1"])
        self.assertEqual(measurement(g)[2], "0.00 V")
        self.assertTrue(g.ready)
        g.touch_meter(loose)
        g.touch_meter(hole(1, 7, TOP_MINUS))
        self.assertEqual(measurement(g), ("Both probes", None, "OPEN"))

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
