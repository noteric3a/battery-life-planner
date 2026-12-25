"""Exercise planner calculations, file imports, exports and interactive workflows."""

import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from battery_quest.paths import ROOT
from battery_quest.planner.breadboard import (
    BATTERIES,
    BOARDS,
    Profile,
    default_supplies,
    demo_board,
    load_catalog,
    place,
    read_board,
    save_board,
    simulate,
)
from battery_quest.planner.charts import EnergyChart, export_results
from battery_quest.planner.kicad_import import import_board
from battery_quest.planner.power_model import Component, Supply, compare_scenarios


class PlannerChecks(unittest.TestCase):
    """Exercise the shared model, saved boards and command-line demo."""

    def setUp(self):
        """Load the catalog and isolate this test's saved files and exports."""
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.catalog = load_catalog()
        self.file = self.folder / "components.json"

    def run_cli(self, *args, commands=""):
        """Run the planner from a temporary directory with scripted terminal input."""
        return subprocess.run([sys.executable, str(ROOT / "main.py"), "--output-dir", str(self.folder), *args],
                              input=commands, text=True, capture_output=True, timeout=40, cwd=self.folder)

    def check_model(self, supply, parts, target=4):
        """Evaluate a single supply and load set against a target in hours."""
        return compare_scenarios([("Test", supply, parts)], target)[0]

    def test_four_hours_and_cutoff(self):
        """Check an 8 Wh pack under a 2 W load and clamp remaining energy at zero."""
        result = self.check_model(Supply(1000, 10, 5, 0.8), [Component("test", 400, 400, 1)])
        self.assertEqual((result.usable_wh, result.load_w, result.runtime_h), (8, 2, 4))
        self.assertEqual([result.remaining_wh(x) for x in (0, 1.5, 4, 5)], [8, 5, 0, 0])

    def test_zero_load_and_duty_endpoints(self):
        """Cover idle-only and active-only loads, including an empty power budget."""
        a = Component("A", 100, 0, 0)
        b = Component("B", 400, 3, 1)
        s = Supply(1000, 10, 5, .8)
        r = self.check_model(s, [a])
        self.assertEqual(r.runtime_h, math.inf)
        self.assertEqual(r.remaining_wh(1000), 8)
        r = self.check_model(s, [a, b])
        self.assertEqual(r.power_w, {"A": 0, "B": 2})
        self.assertEqual(r.runtime_h, 4)

    def test_capacity_efficiency_and_simultaneous_loads(self):
        """Scale runtime with capacity and efficiency while both loads draw power."""
        parts = [Component("A", 100, 0, 1), Component("B", 300, 0, 1)]
        expected = [(1000, .8, 4), (2000, .8, 8), (1000, .4, 2)]
        for capacity, efficiency, hours in expected:
            self.assertEqual(self.check_model(Supply(capacity, 10, 5, efficiency), parts).runtime_h, hours)

    def test_bad_supply_and_components(self):
        """Reject invalid pack, rail and component parameters before simulation."""
        good = Component("OK", 10, 1, .1)
        for supply in (Supply(0), Supply(-1), Supply(battery_v=0), Supply(rail_v=float("nan")),
                       Supply(efficiency=90), Supply(efficiency=0), Supply(efficiency=float("nan"))):
            with self.assertRaises(ValueError):
                self.check_model(supply, [good])
        for parts in ([], [good, good], [Component("", 10, 1, .2)], [Component("bad", 10, 1, 1.2)],
                      [Component("bad", float("inf"), 1, .2)], [Component("bad", -1, 0, .1)]):
            with self.assertRaises(ValueError):
                self.check_model(Supply(), parts)
        with self.assertRaises(ValueError):
            self.check_model(Supply(), [good], 0)

    def test_physical_headers_leds_and_real_packs(self):
        """Check catalog header layouts, onboard indicators and pack capacities."""
        counts = {"pico": (20, {"USER"}), "nano": (15, {"L", "ON", "TX", "RX"}), "esp32": (19, {"5V"})}
        for key, (count, leds) in counts.items():
            board = BOARDS[key]
            self.assertEqual((len(board["left"]), len(board["right"])), (count, count))
            self.assertEqual({led[0] for led in board["leds"]}, leds)
            self.assertIn(key, {p.art for p in self.catalog.values()})
        self.assertEqual(BOARDS["pico"]["right"][:3], ["VBUS", "VSYS", "GND"])
        self.assertEqual(BOARDS["nano"]["left"][9:11], ["A6 / ADC only", "A7 / ADC only"])
        self.assertEqual(BOARDS["esp32"]["right"][-1], "CLK / GPIO6")
        self.assertEqual({b["capacity_mah"] for b in BATTERIES.values()}, {500, 2000, 2200, 2500, 6800})

    def test_catalog_errors(self):
        """Distinguish a missing catalog from invalid component records."""
        with self.assertRaises(FileNotFoundError):
            load_catalog(self.file)
        for data in ([], {}, {"Test": {}}, {"Test": {"active_ma": 4}}, {"Test": []}):
            self.file.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                load_catalog(self.file)

    def test_demo_command_and_export(self):
        """Verify the CLI demo's runtime, exported load totals and chart file."""
        proc = self.run_cli("--demo")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("86.19 h | MISSES", proc.stdout)
        self.assertIn("Recommended · Spektrum 3S", proc.stdout)
        folder, = self.folder.glob("run-*")
        report = json.loads((folder / "results.json").read_text())
        self.assertFalse(report["Your battery"]["meets_target"])
        self.assertTrue(report["Recommended"]["meets_target"])
        self.assertEqual(report["Recommended"]["load_w"], report["Your battery"]["load_w"])
        for case in report.values():
            self.assertEqual(len(case["components"]), 3)
            self.assertAlmostEqual(sum(case["power_w"].values()), case["load_w"])
        self.assertTrue((folder / "comparison.png").read_bytes().startswith(b"\x89PNG"))

    def test_parallel_loads_and_jumper_states(self):
        """Count each parallel load only when both of its jumpers are connected."""
        board = {}
        profile = Profile(100, 0, 1, rail_v=3.3)
        a = place(board, "MCU", profile)
        b = place(board, "MCU", profile)
        self.assertNotEqual(a, b)
        results = simulate(board, default_supplies(), 4)
        self.assertAlmostEqual(results[0].load_w, .66)
        self.assertAlmostEqual(results[1].load_w, .66)
        board[a].ground = False
        self.assertAlmostEqual(simulate(board, default_supplies(), 4)[0].load_w, .33)
        board[b].positive = False
        with self.assertRaisesRegex(ValueError, "both jumpers"):
            simulate(board, default_supplies(), 4)

    def test_recommendation_checks_peak_and_does_not_change_the_load(self):
        """Enforce peak current limits without changing the pulsed load for comparison."""
        board = {}
        place(board, "Pulsed load", Profile(4000, 0, .001))
        chosen = Supply(500, 3.7, product="Adafruit #1578")
        user, recommended = simulate(board, chosen, 1)
        self.assertGreater(user.runtime_h, 1)
        self.assertEqual(user.fit_status, "Exceeds current rating")
        self.assertEqual(recommended.supply.product, "Spektrum 2S")
        self.assertEqual(recommended.components, user.components)
        self.assertEqual(recommended.load_w, user.load_w)
        self.assertEqual(recommended.fit_status, "Meets target")

    def test_live_graph_and_zero_load_report(self):
        """Stop the curve at depletion and export an unbounded runtime as null."""
        board = {}
        place(board, "Test", Profile(400, 0, 1))
        results = simulate(board, [Supply(1000, 10, 5, .8)]*2, 8)
        chart = EnergyChart(results)
        chart.update(2)
        self.assertEqual(list(chart.lines[0].get_ydata()), [8, 4])
        self.assertEqual(chart.lines[0].get_marker(), "None")
        chart.update(8)
        self.assertEqual(list(chart.lines[0].get_xdata()), [0, 4])
        self.assertEqual(chart.lines[0].get_ydata()[-1], 0)
        self.assertEqual(chart.lines[0].get_marker(), "o")
        self.assertGreater(chart.figure.axes[0].get_xlim()[1], chart.horizon)
        self.assertLess(chart.figure.axes[0].get_ylim()[0], 0)
        self.assertAlmostEqual(chart.lines[1].get_ydata()[-1], results[1].usable_wh - 16)
        board[next(iter(board))].profile = Profile(0, 0, 0)
        results = simulate(board, Supply(1000,10,5,.8), 8)
        folder = export_results(results, self.folder)
        saved = json.loads((folder / "results.json").read_text())
        self.assertIsNone(saved["Recommended"]["runtime_h"])

    def test_xml_import_resolves_or_requires_review(self):
        """Resolve known XML parts and require review before simulating unknown loads."""
        xml = self.folder / "design.xml"
        xml.write_text('<export><components><comp ref="U1"><value>Arduino_Nano_v3.x</value></comp>'
                       '<comp ref="R1"><value>10k</value></comp>'
                       '<comp ref="U2"><value>BME280</value><property name="dnp"/></comp>'
                       '</components></export>')
        board = import_board(xml, self.catalog)
        self.assertEqual(list(board), ["U1", "R1"])
        self.assertEqual(board["U1"].profile, self.catalog["Arduino Nano Classic"])
        with self.assertRaisesRegex(ValueError, "R1"):
            simulate(board, default_supplies(), 96)
        board["R1"].positive = False
        self.assertGreater(simulate(board, default_supplies(), 96)[0].runtime_h, 0)

    def test_board_and_native_netlist(self):
        """Check KiCad board and netlist imports, including unpopulated footprints."""
        board_file = self.folder / "board.kicad_pcb"
        board_file.write_text('(kicad_pcb (footprint "A" (property "Reference" "U1") '
                              '(property "Value" "BME280")) (footprint "B" (attr smd dnp) '
                              '(property "Reference" "U2")) (footprint "C" (fp_text reference "U3") '
                              '(fp_text value "New MCU")))')
        board = import_board(board_file, self.catalog)
        self.assertEqual(list(board), ["U1", "U3"])
        self.assertIsNone(board["U3"].profile)
        imported = import_board(ROOT / "examples/sensor-node.net", self.catalog)
        self.assertEqual(len(simulate(imported, default_supplies(), 24)[0].components), 3)

    def test_reject_bad_kicad_files(self):
        """Reject incomplete structures and duplicate component references."""
        for suffix, text in ((".kicad_pcb", "(kicad_pcb ("), (".net", "(export)"), (".xml", "<bad"),
                             (".xml", '<export><components><comp ref="U1"/><comp ref="U1"/></components></export>')):
            path = self.folder / f"broken{suffix}"
            path.write_text(text)
            with self.assertRaises(ValueError):
                import_board(path, self.catalog)

    def test_save_restore_preserves_both_schedules_and_open_jumpers(self):
        """Compare simulation results before and after saving schedules and loose leads."""
        board = demo_board(self.catalog)
        ref = place(board, "Unknown", None)
        board[ref].ground = False
        supplies = [Supply(), Supply(1000, 10, 3.3, .8)]
        save_board(self.file, board, supplies, 17)
        restored, packs, target = read_board(self.file)
        self.assertEqual((packs, target), (supplies[0], 17))
        self.assertEqual(restored[ref], board[ref])
        self.assertEqual(simulate(restored, packs, target), simulate(board, supplies, 17))


class GameControls(unittest.TestCase):
    """Check the planner interface against the same model used in the CLI."""

    def test_click_edit_import_run_pause_and_export(self):
        """Exercise the graphical workflow from board editing through runtime export."""
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
        os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
        import pygame as pg
        import pygame_gui as gui

        from battery_quest.common.console import font
        from battery_quest.workbench.game import TEST_SECONDS, Workbench
        from battery_quest.workbench.setup_art import action_rect

        pg.init()
        font.cache_clear()
        self.addCleanup(pg.quit)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            app = Workbench(pg.display.set_mode((1280, 784)), load_catalog(), output)

            from battery_quest.common.wiring import pin_end
            from battery_quest.workbench.bench_view import body_rect, xy

            def mouse(kind, pos, button=1):
                """Dispatch a pointer event directly to the test workbench."""
                app.event(pg.event.Event(kind, pos=pos, button=button))

            def click(x, y):
                """Refresh widget targets before sending a complete left click."""
                app.manager.update(.01)
                app.draw()
                mouse(pg.MOUSEBUTTONDOWN, (x, y))
                mouse(pg.MOUSEBUTTONUP, (x, y))

            def drag(start, end):
                """Simulate a press, move and release between two screen coordinates."""
                app.draw()
                mouse(pg.MOUSEBUTTONDOWN, start)
                mouse(pg.MOUSEMOTION, end)
                mouse(pg.MOUSEBUTTONUP, end)

            def connect(a, b):
                """Wire two endpoints by clicking their resolved board holes."""
                click(*xy(app.bench.end_hole(a)))
                click(*xy(app.bench.end_hole(b)))

            def press(caption):
                """Send a button event to the dialog action with the requested caption."""
                widget = next(b for b in app.dialogs.actions if b.text == caption)
                app.event(pg.event.Event(gui.UI_BUTTON_PRESSED, ui_element=widget))

            click(640, 581)  # Open a fresh Sandbox
            click(1122, 224)  # Boards
            click(1188, 333)  # Try Pico
            click(1045, 224)  # All
            # Drag a sensor onto four separate upper-bank strips.
            target = body_rect("bme280", (0, 24, 2)).center
            drag((98, 378), target)
            self.assertEqual(app.board.wiring.positions["P3"], (0, 24, 2))
            self.assertNotIn("P3", app.bench.nets.powered)
            connect(pin_end("P1", "right4"), pin_end("P3", "VDD"))
            connect(pin_end("P1", "right2"), pin_end("P3", "GND"))
            self.assertIn("P3", app.bench.nets.powered)
            connect(pin_end("P1", "left5"), pin_end("P3", "SDA"))  # GP4
            connect(pin_end("P1", "left6"), pin_end("P3", "SCL"))  # GP5
            self.assertIn("P3", app.bench.nets.signal_ready)
            # Repositioning the body retains pin-terminated leads.
            new = body_rect("bme280", (0, 25, 1)).center
            drag(target, new)
            self.assertEqual(app.board.wiring.positions["P3"], (0, 25, 1))
            self.assertIn("P3", app.bench.nets.signal_ready)
            click(*body_rect("pico", app.board.wiring.positions["P1"]).center)
            click(799, 562)
            self.assertEqual(app.pin_ref, "P1")
            click(895, 132)
            click(911,563)
            fields = app.dialogs.fields
            fields["Active current (mA)"].set_text("-1")
            press("Save load")
            self.assertTrue(app.dialogs.open)
            fields["Active current (mA)"].set_text("22")
            press("Save load")
            self.assertEqual(app.board["P1"].profile.active_ma, 22)

            click(720, 133)
            pack_menu = next(iter(app.dialogs.menus))
            app.event(pg.event.Event(gui.UI_DROP_DOWN_MENU_CHANGED, ui_element=pack_menu, text="Adafruit #1578"))
            app.dialogs.fields["target"].set_text("24")
            press("Save setup")
            self.assertEqual(app.target, 24)
            self.assertEqual((app.supply.product, app.supply.capacity_mah), ("Adafruit #1578", 500))

            click(900, 133)
            picker = app.dialogs.window
            picker.kill()
            app.event(pg.event.Event(gui.UI_FILE_DIALOG_PATH_PICKED, ui_element=picker,
                                     text=str(ROOT / "examples/sensor-node.net")))
            self.assertEqual(app.dialogs.panel.kind, "import")
            click(*action_rect("import", "danger").center)
            self.assertEqual(list(app.board), ["U1", "U2", "D1"])
            click(496, 131)
            self.assertTrue((output / "breadboard.json").is_file())

            click(880, 608)
            app.advance(2)
            pixels = pg.image.tobytes(app.plot, "RGB")
            click(740, 683)
            app.advance(2)
            self.assertEqual(app.elapsed, 2)
            click(740, 683)
            app.advance(TEST_SECONDS)
            self.assertNotEqual(pg.image.tobytes(app.plot, "RGB"), pixels)
            self.assertAlmostEqual(app.hours, app.chart.horizon)
            click(896, 683)
            self.assertEqual(len(list(output.glob("run-*/results.json"))), 1)
            click(1172, 131)
            self.assertIsNone(app.chart)


if __name__ == "__main__":
    unittest.main(verbosity=2)
