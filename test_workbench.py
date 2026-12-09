import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg
import pygame_gui as gui

from battery_view import assess
from bench_view import SHELL, xy
from breadboard import (
    BATTERIES,
    Socket,
    load_catalog,
    read_board,
    simulate,
)
from console import SIZE, font
from game import TEST_SECONDS, Workbench
from wiring import TOP_MINUS, TOP_PLUS, Feed, Wiring, hole, normalized_wire, pin_end


class WorkbenchChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        font.cache_clear()
        cls.surface = pg.display.set_mode(SIZE)
        cls.catalog = load_catalog()

    @classmethod
    def tearDownClass(cls):
        pg.quit()

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Workbench(self.surface, self.catalog, Path(temp.name))

    def click(self, pos, button=1):
        self.app.draw()
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=pos, button=button))
        self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=pos, button=button))

    def key(self, key, mod=0):
        self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=mod))

    def jump(self, a, b):
        self.app.board.wiring.wires.add(normalized_wire(a, b))

    def add(self, ref, name, pos):
        app = self.app
        self.assertTrue(app.board.wiring.fits(app.board, self.catalog[name].art, pos))
        app.board[ref] = Socket(name, self.catalog[name])
        app.board.wiring.positions[ref] = pos

    def results(self):
        self.app.bench.refresh()
        return simulate(self.app.board, self.app.supplies, self.app.target, strict=True)

    def test_empty_board_flash_tutorial_and_open_previous(self):
        app = self.app
        self.assertEqual(app.view, "home")
        self.click((300, 387))
        self.click((880, 607))
        self.assertIn("empty", app.error)
        self.assertIsNone(app.chart)
        app.draw()
        first = self.surface.get_at((18, 743))
        app.advance(0.6)
        app.draw()
        self.assertNotEqual(self.surface.get_at((18, 743)), first)
        self.click((1200, 132))
        self.click((300, 519))
        self.assertEqual(app.lesson, 0)
        self.click((1130, 685))
        self.assertEqual(app.lesson, 1)
        self.click((1010, 685))
        self.assertIsNone(app.lesson)
        self.click((495, 132))  # Explicit Save board
        self.click((1200, 132))
        self.click((300, 452))
        self.assertEqual(app.bench.nets.powered, {"P1", "P2"})
        self.assertIsNone(app.lesson)

    def test_lost_ground_and_actual_load_changes(self):
        app = self.app
        app.demo()
        base = self.results()[0]
        current = app.board["P1"].profile
        app.update_part("P1", "Pico test", replace(current, active_ma=current.active_ma + 10))
        updated = self.results()[0]
        self.assertAlmostEqual(updated.load_w - base.load_w, 0.025)
        self.assertLess(updated.runtime_h, base.runtime_h)
        wire = normalized_wire(hole(0, 4, TOP_MINUS), pin_end("P1", "right2"))
        app.bench.remove_wire(wire)
        app.start_test()
        self.assertIn("P1 Pico test needs GND", app.error)
        self.assertIsNone(app.chart)
        app.edits.history()
        app.start_test()
        self.assertEqual(app.chart.results[0].load_w, updated.load_w)
        app.back()
        app.board.wiring.wires.clear()
        app.bench.refresh()
        app.start_test()
        self.assertIsNone(app.chart)

    def test_parallel_leds_fit_adjacent_rows_and_sum(self):
        app = self.app
        app.demo()
        base = self.results()[0]
        self.add("D2", "Kingbright WP7113ID", (0, 25, 8))
        result = self.results()[0]
        self.assertAlmostEqual(result.load_w - base.load_w, 0.0165)
        self.assertLess(result.runtime_h, base.runtime_h)
        self.assertFalse(app.board.wiring.fits(app.board, "led", (0, 25, 7)))

    def test_two_leds_and_a_resistor_in_series_on_five_volts(self):
        self.app.create_board()
        self.add("D1", "Kingbright WP7113ID", (0, 1, 2))
        self.add("D2", "Kingbright WP7113ID", (0, 5, 2))
        self.add("R1", "330 Ω resistor", (0, 10, 2))
        for a, b in (
            (hole(0, 1, TOP_PLUS), pin_end("D1", "A")),
            (pin_end("D1", "K"), pin_end("R1", "1")),
            (pin_end("R1", "2"), pin_end("D2", "A")),
            (pin_end("D2", "K"), hole(0, 1, TOP_MINUS)),
        ):
            self.jump(a, b)
        case = self.results()[0]
        active = (5 - 2 * 1.9) / 330 * 1000
        self.assertEqual(len(case.components), 3)
        for part in case.components:
            self.assertAlmostEqual(part.active_ma, active)
        self.assertAlmostEqual(case.load_w, 5 * active / 1000 * 0.5)
        self.app.save_feed("S1", Feed(voltage=3.3))
        with self.assertRaisesRegex(ValueError, "3.8 V"):
            self.results()

    def test_sources_rails_rotation_and_legacy_save(self):
        app = self.app
        app.demo()
        layout = app.board.wiring
        old = layout.encoded()
        del old["feeds"]
        old["jumpers"] = [w for w in old["jumpers"] if w[1][0] != "source"]
        migrated = Wiring.decode(old, app.board)
        self.assertTrue(Feed().leads("S1") <= migrated.wires)
        for i in range(1, 9):
            app.save_feed(f"X{i}", Feed(f"Rail {i}", i, True, 3.3))
        app.bench.extend()
        self.add("R1", "330 Ω resistor", (0, 43, 2))
        self.jump(pin_end("R1", "1"), hole(0, 45, TOP_PLUS))
        self.jump(pin_end("R1", "2"), hole(0, 45, TOP_MINUS))
        app.bench.select(["P1"])
        app.edits.rotate()
        self.assertEqual(app.board.wiring.turns["P1"], 2)
        self.assertIn("P1", app.bench.nets.powered)
        app.save()
        saved, _, _ = read_board(app.save_path)
        self.assertEqual(saved.wiring, app.board.wiring)
        self.assertIn("R1", app.bench.nets.powered)
        app.remove_feed("S1")
        with self.assertRaisesRegex(ValueError, "GND"):
            self.results()

    def test_box_cut_undo_redo_and_replace(self):
        app = self.app
        app.demo()
        app.lesson = None
        self.click((194, 668))
        app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(260, 184), button=1))
        app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=(948, 518), button=1))
        self.assertEqual(app.bench.refs(), {"P1", "P2"})
        self.key(pg.K_x, pg.KMOD_CTRL)
        self.assertFalse(app.board)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(app.bench.refs(), {"P1", "P2"})
        self.key(pg.K_z, pg.KMOD_CTRL | pg.KMOD_SHIFT)
        self.assertFalse(app.board)
        self.key(pg.K_v, pg.KMOD_CTRL)
        self.assertEqual(len(app.board), 2)
        app.demo()
        before = set(app.board.wiring.wires)
        self.click(app.bench.rect("P2").center, 3)
        self.assertTrue(app.edits.menu)
        app.draw()
        _, options = app.edits.menu
        index = next(i for i, (name, _) in enumerate(options) if name == "Replace…")
        rect, _ = app.canvas.targets[index]
        self.click(rect.center)
        self.assertEqual(app.edits.replacing, "P2")
        self.click((89, 375))  # BME280
        self.assertEqual(app.board["P2"].profile.art, "bme280")
        self.assertTrue(all(("pin", "P2") not in [e[:2] for e in wire] for wire in app.board.wiring.wires))
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(app.board.wiring.wires, before)

    def test_zoom_pointer_and_wire_hover_near_extension(self):
        app = self.app
        app.create_board()
        app.bench.extend()
        bench = app.bench
        anchor = (SHELL.centerx + 50, SHELL.centery)
        previous = bench.camera.world(anchor)
        bench.zoom(1.6, anchor)
        self.assertLessEqual(max(abs(a - b) for a, b in zip(previous, bench.camera.world(anchor))), 1)
        self.click((95, 418))  # Arm the red LED from the library
        self.click(anchor)
        self.assertGreaterEqual(app.board.wiring.positions["P1"][1], 30)
        self.assertEqual(bench.hit(xy(bench.end_hole(pin_end("P1", "K")))), pin_end("P1", "K"))
        app.demo()
        app.draw()
        lead = normalized_wire(hole(0, 1, TOP_PLUS), pin_end("P1", "right0"))
        path = app.bench.routes[lead]
        point = path[len(path) // 2]
        app.bench.move_pointer(point)
        app.draw()
        self.assertEqual(app.bench.wire_at(point), lead)
        self.assertEqual(self.surface.get_at(point)[:3], (255, 197, 114))

    def test_series_and_parallel_wiring_commands(self):
        app = self.app
        app.create_board()
        self.add("D1", "Kingbright WP7113ID", (0, 1, 2))
        self.add("D2", "Green LED · WP7113GD", (0, 5, 2))
        self.jump(hole(0, 1, TOP_PLUS), pin_end("D1", "A"))
        self.jump(hole(0, 1, TOP_MINUS), pin_end("D1", "K"))
        app.bench.refresh()
        app.edits.arm_join("series", "D1")
        app.edits.finish_join("D2")
        series = self.results()[0]
        self.assertAlmostEqual(series.load_w, 0.025)
        app.edits.history()
        app.edits.arm_join("parallel", "D1")
        app.edits.finish_join("D2")
        self.assertAlmostEqual(self.results()[0].load_w, 0.050)

    def test_battery_fit_info_and_double_speed(self):
        app = self.app
        app.demo()
        self.click((326, 609))
        self.assertTrue(app.dialogs.open)
        widget = next(w for w in app.dialogs.actions if w.text == "Got it")
        app.event(pg.event.Event(gui.UI_BUTTON_PRESSED, ui_element=widget))
        self.assertFalse(app.dialogs.open)
        app.start_test()
        self.click((616, 595))
        app.advance(2)
        self.assertEqual(app.elapsed, 4)
        app.advance(TEST_SECONDS)
        self.click((1111, 598))
        self.assertEqual(app.view, "batteries")
        self.click((170, 255))
        self.assertEqual(app.pack_key, "Adafruit #1578")
        case = app.chart.results[0]
        pack = BATTERIES["Adafruit #1578"]
        self.assertEqual(assess(pack, case).status, "Too little energy")
        self.assertEqual(assess(pack, replace(case, target_h=1)).status, "Meets target")
        self.assertEqual(assess({**pack, "continuous_ma": 1}, case).status, "Exceeds current rating")
        self.click((1135, 133))
        self.assertEqual(app.view, "graph")

    def test_source_form_and_info_preserve_setup_fields(self):
        app = self.app
        app.demo()
        app.lesson = None

        def press(text):
            button = next(w for w in app.dialogs.actions if w.text == text)
            app.event(pg.event.Event(gui.UI_BUTTON_PRESSED, ui_element=button))

        self.click((352, 133))
        self.click((114, 240))
        app.dialogs.fields["name"].set_text("Sensor rail")
        app.dialogs.fields["voltage"].set_text("3.3")
        press("Save output")
        self.assertEqual(app.board.wiring.feeds["S2"], Feed("Sensor rail", 0, True, 3.3))
        self.assertTrue(Feed("Sensor rail", 0, True).leads("S2") <= app.board.wiring.wires)
        self.click((1120, 133))
        self.click((736, 133))
        app.dialogs.fields["target"].set_text("36")
        press("ⓘ  Compare scenarios")
        press("Got it")
        self.assertTrue(app.dialogs.open)
        self.assertEqual(app.dialogs.fields["target"].get_text(), "36")
        press("Save setup")
        self.assertEqual(app.target, 36)
        app.edits.history()
        self.assertEqual(app.target, 96)

    def test_series_resistors_in_parallel_with_other_load(self):
        app = self.app
        app.demo()
        expected = self.results()[0].load_w
        self.add("R1", "330 Ω resistor", (1, 1, 2))
        self.add("R2", "1,000 Ω resistor", (1, 7, 2))
        app.save_feed("S2", Feed("Resistors", 1, False, 3.3))
        self.jump(hole(1, 1, TOP_PLUS), pin_end("R1", "1"))
        self.jump(pin_end("R1", "2"), pin_end("R2", "1"))
        self.jump(pin_end("R2", "2"), hole(1, 1, TOP_MINUS))
        watts = self.results()[0].load_w
        self.assertAlmostEqual(watts - expected, 3.3**2 / 1330)
        app.save_feed("S2", Feed("Resistors", 1, False, 5))
        self.assertAlmostEqual(self.results()[0].load_w - expected, 5**2 / 1330)

    def esp32_led(self):
        app = self.app
        app.create_board()
        self.add("P1", "ESP32-DevKitC V4", (0, 0, 0))
        self.add("P2", "Kingbright WP7113ID", (0, 21, 7))
        for a, b in (
            (hole(0, 6, TOP_PLUS), pin_end("P1", "left0")),
            (hole(0, 6, TOP_MINUS), pin_end("P1", "right6")),
            (pin_end("P1", "left14"), pin_end("P2", "A")),
            (pin_end("P2", "K"), hole(0, 24, TOP_MINUS)),
        ):
            self.jump(a, b)
        app.supplies = [replace(s, rail_v=3.3) for s in app.supplies]
        app.bench.refresh()
        return app

    def test_esp32_direct_header_and_gpio13_on_both_scenarios(self):
        app = self.esp32_led()
        self.assertEqual(app.bench.nets.powered, {"P1", "P2"})
        self.assertIn("powered via 3V3", app.bench.describe("P1"))
        self.assertFalse(app.bench.nets.power_led_on("P1"))
        self.assertTrue(app.bench.nets.power_led_on("P2"))
        for case in self.results():
            esp, led = case.components
            self.assertEqual((esp.rail_v, led.rail_v), (3.3, 3.3))
            self.assertAlmostEqual(case.load_w, (esp.average_ma() + led.average_ma()) * 3.3 / 1000)
        app.supplies[1] = replace(app.supplies[1], rail_v=5)
        app.start_test()
        self.assertIn("Alternative", app.error)
        self.assertIn("3V3 pin sees 5 V", app.error)
        self.assertIsNone(app.chart)
        app.save_feed("S1", Feed(voltage=3.3))
        app.start_test()
        self.assertEqual(app.view, "graph")

    def test_esp32_wrong_header_dual_feed_and_ground(self):
        app = self.esp32_led()
        app.board.wiring.wires.remove(normalized_wire(hole(0, 6, TOP_PLUS), pin_end("P1", "left0")))
        self.jump(hole(0, 6, TOP_PLUS), pin_end("P1", "left18"))
        with self.assertRaisesRegex(ValueError, "5V pin sees 3.3 V"):
            self.results()
        app.save_feed("S1", Feed(voltage=5))
        self.assertTrue(app.bench.nets.power_led_on("P1"))
        self.assertEqual(self.results()[0].components[0].rail_v, 5)
        app.save_feed("S2", Feed("Second", 0, True, 3.3))
        self.jump(("source", "S2", "+"), pin_end("P1", "left0"))
        with self.assertRaisesRegex(ValueError, "Both power headers"):
            self.results()
        app.remove_feed("S2")
        app.board.wiring.wires.remove(normalized_wire(hole(0, 6, TOP_MINUS), pin_end("P1", "right6")))
        with self.assertRaisesRegex(ValueError, "GND"):
            self.results()
