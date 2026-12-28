"""Exercise workbench editing, tutorials, wiring diagnostics and battery results through Pygame."""

import json
import os
import tempfile
import unittest
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg
import pygame_gui as gui

from battery_quest.common.console import SIZE, font
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, Feed, Wiring, hole, normalized_wire, pin_end
from battery_quest.planner.breadboard import (
    BATTERIES,
    Socket,
    load_catalog,
    read_board,
    simulate,
)
from battery_quest.workbench import preferences
from battery_quest.workbench.battery_view import assess
from battery_quest.workbench.bench_view import (
    BAND_COLORS,
    SHELL,
    component_image,
    profile_image,
    resistor_bands,
)
from battery_quest.workbench.game import PLOT_RECT, TEST_SECONDS, Workbench
from battery_quest.workbench.setup_art import action_rect
from battery_quest.workbench.tutorial import CARD, HOME, PART, SKIP_WIRING, STEPS
from battery_quest.workbench.workbench_ui import CATEGORIES, category, filtered_parts


class WorkbenchChecks(unittest.TestCase):
    """Exercise planner interactions through the Pygame event loop."""

    @classmethod
    def setUpClass(cls):
        """Initialize Pygame, the shared workbench display and component presets."""
        pg.init()
        font.cache_clear()
        cls.surface = pg.display.set_mode(SIZE)
        cls.catalog = load_catalog()

    @classmethod
    def tearDownClass(cls):
        """Shut down the display after the workbench tests finish."""
        pg.quit()

    def setUp(self):
        """Start each workbench with an isolated folder for saves and reports."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = Workbench(self.surface, self.catalog, Path(temp.name))

    def click(self, pos, button=1):
        """Draw current targets and deliver a complete mouse click."""
        self.app.draw()
        self.app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=pos, button=button))
        self.app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=pos, button=button))

    def key(self, key, mod=0):
        """Send a key press with optional shortcut modifiers."""
        self.app.event(pg.event.Event(pg.KEYDOWN, key=key, mod=mod))

    def jump(self, a, b):
        """Join two board endpoints using the editor's canonical wire key."""
        self.app.board.wiring.wires.add(normalized_wire(a, b))

    def add(self, ref, name, pos):
        """Check the footprint before installing a catalog part at the given position."""
        app = self.app
        self.assertTrue(app.board.wiring.fits(app.board, self.catalog[name].art, pos))
        app.board[ref] = Socket(name, self.catalog[name])
        app.board.wiring.positions[ref] = pos

    def results(self):
        """Refresh the breadboard nets and simulate with strict wiring validation."""
        self.app.bench.refresh()
        return simulate(self.app.board, self.app.supply, self.app.target, strict=True)

    def test_library_search_scroll_drag_and_logic_pinout(self):
        """Find and place a logic chip, then inspect its physical pin assignments."""
        app = self.app
        app.create_board()
        app.draw()
        app.bench.move_pointer((115, 322))
        app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=-1))
        self.assertEqual(app.library_page, 1)
        self.click((1206, 294))  # Logic
        self.assertEqual((app.category, app.library_page), ("Logic", 0))
        self.click((91, 220))
        app.event(pg.event.Event(pg.TEXTINPUT, text="sn74hc08n"))
        self.assertEqual([n for n, p in filtered_parts(app)], ["74HC08 AND"])
        app.draw()
        app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(90, 263), button=1))
        app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=(585, 345), button=1))
        self.assertEqual(app.board["P1"].profile.art, "74hc08")
        self.assertEqual(app.board.wiring.positions["P1"][2], 4)
        self.key(pg.K_f, pg.KMOD_GUI)
        self.key(pg.K_BACKSPACE)
        self.assertIn("P1", app.board)
        self.key(pg.K_ESCAPE)
        self.assertFalse(app.search.get_text())
        self.click((797, 560))
        self.assertEqual(app.pin_ref, "P1")
        self.click((99, 282))
        self.assertIsNone(app.pin_ref)
        self.assertEqual(app.bench.pending, pin_end("P1", "VCC"))

    def test_imported_load_review_opens_each_unresolved_part(self):
        """Find each missing current profile from the board and save it with the existing editor."""
        app = self.app
        self.click((640, 581))
        path = app.output_dir / "parts.xml"
        path.write_text(
            '<export><components><comp ref="U1"><value>Custom driver</value></comp>'
            '<comp ref="U2"><value>Custom timer</value></comp></components></export>', encoding="utf-8",
        )
        app.event(pg.event.Event(pg.DROPFILE, file=str(path)))
        self.click(action_rect("import", "danger").center)
        self.assertIn("Use Set current", app.notice)
        wiring = deepcopy(app.board.wiring)

        for ref, current in (("U1", 3.5), ("U2", 7.0)):
            with self.subTest(part=ref):
                self.click((650, 563))
                self.assertEqual(app.bench.selected, ref)
                fields = app.dialogs.fields
                fields["Active current (mA)"].set_text(str(current))
                fields["Sleep current (mA)"].set_text("0")
                fields["Time active (%)"].set_text("100")
                save = next(button for button in app.dialogs.actions if button.text == "Save load")
                app.event(pg.event.Event(gui.UI_BUTTON_PRESSED, ui_element=save))
                self.assertFalse(app.dialogs.open)
                self.assertEqual(app.board[ref].profile.active_ma, current)

        app.draw()
        self.assertTrue(all(action != app.review_current for _, action in app.canvas.targets))
        self.assertEqual(app.board.wiring, wiring)
        self.click((881, 605))
        self.assertEqual(app.view, "graph")

    def test_library_categories_values_and_artwork(self):
        """Check category coverage, component values and rendered catalog sprites."""
        app = self.app
        app.create_board()
        self.assertEqual({category(p) for p in self.catalog.values()}, set(CATEGORIES) - {"All"})
        app.search.set_text("AND")
        self.assertEqual({p.art for _, p in filtered_parts(app)}, {"74hc08", "74hc11", "74hc21"})
        for query, expected in (("4.7k", "4,700 Ω resistor"), ("1MΩ", "1,000,000 Ω resistor"),
                                ("ssd1306", "SSD1306 OLED"), ("adafruit #169", "SG92R servo")):
            app.search.set_text(query)
            self.assertEqual([n for n, p in filtered_parts(app)], [expected])
        markings = set()
        for part in self.catalog.values():
            for turns in (0, 2):
                image, offset = profile_image(part, True, turns)
                self.assertTrue(image.get_rect().collidepoint(offset))
            if part.art == "capacitor":
                markings.add(pg.image.tobytes(image, "RGBA"))
        self.assertEqual(len(markings), 5)

    def test_logic_example_is_undoable_and_drives_the_led(self):
        """Verify the example lights its LED and can be undone in one step."""
        app = self.app
        app.create_board()
        app.filter_parts("Logic")
        self.click((1187, 335))
        self.assertEqual(app.bench.nets.logic_state("P1", "1Y"), "HIGH")
        self.assertTrue(app.bench.nets.power_led_on("P3"))
        self.assertAlmostEqual(self.results()[0].load_w, .00751)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertFalse(app.board)

    def test_empty_sandbox_flash_wiring_guide_and_reopen(self):
        """Exercise the Sandbox battery tools, guide and saved board on its normal route."""
        app = self.app
        self.assertEqual(app.view, "home")
        self.click((640, 581))
        self.click((880, 607))
        self.assertIn("empty", app.error)
        self.assertIsNone(app.chart)
        app.draw()
        first = self.surface.get_at((18, 743))
        app.advance(0.6)
        app.draw()
        self.assertNotEqual(self.surface.get_at((18, 743)), first)
        self.click((1200, 132))
        self.click((640, 581))
        self.click((1040, 73))
        self.assertEqual(app.lesson.index, 0)
        self.click((1130, 604))
        self.assertEqual(app.lesson.index, 1)
        self.click((1130, 669))
        self.assertIsNone(app.lesson)
        self.click((495, 132))  # Explicit Save board
        self.click((1200, 132))
        self.click((640, 581))
        self.assertEqual(app.bench.nets.powered, {f"P{i}" for i in range(1, 9)})
        self.assertIsNone(app.lesson)

    def test_guided_build_requires_placement_and_skip_builds_the_same_circuit(self):
        """Require manual placement or an explicit skip that completes the same build."""
        app = self.app
        self.click((640, 581))
        self.click((1040, 73))
        guide = app.lesson
        self.assertFalse(app.board)
        self.assertEqual({s.category for s in STEPS}, set(CATEGORIES) - {"All"})
        self.click(guide.target.center)  # No selected part yet.
        self.click((881, 607))  # Workbench Run is unavailable until the build is complete.
        self.key(pg.K_DELETE)
        self.assertEqual(guide.index, 0)
        app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=CARD.center, button=1))
        app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=(923, 498), button=1))
        self.assertEqual(guide.index, 0)
        self.assertFalse(app.board)
        self.key(pg.K_ESCAPE)
        for i, step in enumerate(STEPS):
            self.assertEqual(app.category, step.category)
            self.assertEqual(category(app.catalog[step.part]), step.category)
            self.assertTrue(app.board.wiring.fits(app.board, guide.profile.art, step.spot))
            target = guide.target.center
            if i % 2 == 0:
                self.click(CARD.center)
                self.click(target)
            else:
                app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=CARD.center, button=1))
                app.event(pg.event.Event(pg.MOUSEMOTION, pos=target))
                app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=target, button=1))
            self.assertEqual(app.board[f"P{i+1}"].label, step.part)
            for j, lead in enumerate(step.leads):
                self.assertEqual((guide.index, guide.wire_index), (i, j))
                self.assertNotIn(normalized_wire(*lead), app.bench.layout.wires)
                start, end = lead if j % 2 == 0 else reversed(lead)
                self.click(guide.point(start))
                self.assertEqual(app.bench.pending, start)
                self.assertEqual(guide.next_end, end)
                self.assertNotIn(normalized_wire(*lead), app.bench.layout.wires)
                self.click(guide.point(end))
                self.assertIsNone(app.bench.pending)
                self.assertIn(normalized_wire(*lead), app.bench.layout.wires)
            self.assertEqual(guide.index, i + 1)
        self.assertTrue(guide.finished)
        self.assertEqual(app.bench.nets.powered, set(app.board))
        self.assertEqual(app.bench.nets.signal_ready, {"P2", "P3", "P4"})
        self.assertTrue(app.bench.nets.power_led_on("P7"))
        self.click((1120, 606))
        self.assertEqual(app.view, "batteries")
        self.click((120, 320))  # Pick the original Adafruit pack.
        self.click((120, 650))
        self.assertEqual(app.view, "graph")
        self.assertEqual(len(app.chart.results[0].components), 8)
        manual = deepcopy(app.design())
        app.demo()
        self.click((1120, 606))
        self.assertEqual(len(app.board), 1)
        self.click((1120, 672))
        self.assertEqual(app.design(), manual)
        self.assertIsNone(app.lesson)
        self.assertEqual(app.view, "editor")

    def open_guided_batteries(self):
        """Skip the construction steps and enter the guided battery picker."""
        self.app.demo()
        for _ in STEPS:
            self.click((1120, 606))
        self.click((1120, 606))  # Choose battery
        self.assertEqual(self.app.view, "batteries")

    def test_guided_simulation_uses_the_selected_pack_and_explains_live_results(self):
        """Follow a selected pack through the tutorial's live runtime explanation."""
        app = self.app
        self.open_guided_batteries()
        self.click((120, 650))  # The run button needs a pack selection.
        self.assertIsNone(app.chart)
        self.click((160, 511))  # Spektrum 3S
        self.assertEqual(app.pack_key, "Spektrum 3S")
        self.assertEqual(app.supply.product, "Adafruit #328")
        self.assertIn("21.98 Wh", app.lesson.run()[1])
        self.click((160, 650))
        self.assertEqual(app.view, "graph")
        self.assertEqual(app.supply.product, "Spektrum 3S")
        self.click((1100, 591))  # Applying the recommendation waits for the comparison.
        self.assertEqual(app.supply.product, "Spektrum 3S")
        self.click((740, 683))
        app.advance(1)
        self.assertEqual(app.elapsed, 0)
        self.click((740, 683))
        self.click((600, 683))
        app.advance(1)
        self.assertEqual(app.elapsed, 2)
        self.click((1236, 46))  # Settings pause the guide as well as the chart.
        app.advance(TEST_SECONDS)
        self.assertEqual(app.elapsed, 2)
        self.key(pg.K_ESCAPE)
        app.advance(TEST_SECONDS)
        self.assertIn("59.43 h short", app.lesson.runtime()[1])
        x, _ = app.chart.axes.transData.transform((0, 0))
        app.event(pg.event.Event(pg.MOUSEMOTION, pos=(PLOT_RECT.left + round(x), PLOT_RECT.centery)))
        self.assertIn("21.978 Wh left (100.0%)", app.lesson.runtime()[2])
        self.click((1000, 130))
        self.assertIn("500 mW", app.lesson.loads()[1])
        self.assertIn("83%", app.lesson.loads()[1])
        self.click((1000, 130))
        self.assertTrue(app.lesson.comparing)
        self.assertIn("Spektrum 3S Pro", app.lesson.compare()[1])
        self.click((1100, 591))
        self.assertIsNone(app.lesson)
        self.assertEqual(app.supply.product, "Spektrum 3S Pro")
        self.assertEqual(app.elapsed, TEST_SECONDS)
        self.click((1170, 132))
        self.assertEqual(app.view, "editor")
        self.assertEqual(app.bench.nets.powered, set(app.board))

    def test_guided_test_can_keep_the_recommended_pack_or_explain_no_fit(self):
        """Check the tutorial's advice for a matching pack and an unattainable target."""
        app = self.app
        for target, explanation in ((96, "one line"), (500, "external power")):
            app.demo()
            app.target = target
            for _ in STEPS:
                app.lesson.skip_step()
            self.click((1120, 606))
            self.click((150, 568))  # Spektrum 3S Pro
            self.click((160, 650))
            self.assertEqual(len(app.chart.series), 1)
            self.click((740, 683))  # Pause, then skip playback.
            self.click((1000, 130))
            self.assertFalse(app.paused)
            self.assertEqual(app.elapsed, TEST_SECONDS)
            self.click((1000, 130))  # Skip graph hover.
            self.click((1000, 130))  # Next
            self.assertIn(explanation, app.lesson.compare()[2])
            self.click((1180, 130))  # Finish
            self.assertIsNone(app.lesson)
            self.assertEqual(app.view, "graph")
            self.assertEqual(app.supply.product, "Spektrum 3S Pro")
            self.click((1100, 683))
            self.assertEqual(app.view, "batteries")

    def test_skip_power_guide_preserves_the_circuit_and_the_current_test(self):
        """Leave the walkthrough without losing the build or simulation progress."""
        app = self.app
        self.open_guided_batteries()
        original = deepcopy(app.design())
        self.click((150, 568))
        self.click((1180, 130))
        self.assertEqual(app.view, "editor")
        self.assertIsNone(app.lesson)
        self.assertEqual(app.design(), original)
        self.open_guided_batteries()
        self.click((1000, 130))  # Skip the choice to use the default.
        self.click((1000, 130))  # Start with the default.
        app.advance(1)
        self.click((1180, 130))  # Leave the tutorial during the test.
        self.assertEqual(app.view, "graph")
        self.assertIsNone(app.lesson)
        self.assertEqual(app.elapsed, 1)
        self.assertEqual(app.design(), original)

    def test_guide_rejects_wrong_contacts_and_allows_skipping_during_a_wire(self):
        """Reject incorrect pins and safely finish a partially drawn wire on skip."""
        app = self.app
        app.demo()
        guide = app.lesson
        self.click(CARD.center)
        self.click(guide.target.center)
        self.assertEqual(app.bench.layout.wires, Feed().leads("S1"))
        self.assertFalse(app.bench.nets.powered)
        a, b = guide.lead
        x, y = guide.point(a)
        self.click((x + 12, y))  # The outer edge of the ring is clickable.
        self.assertEqual(app.bench.pending, a)
        self.click(guide.point(pin_end("P1", "right2")))
        self.assertTrue(guide.hint)
        self.assertEqual(app.bench.pending, a)
        self.assertEqual(guide.wire_index, 0)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(app.bench.pending)
        self.click(guide.point(b))
        self.click((1120, 606))  # Skip this wire only.
        self.assertIn(normalized_wire(a, b), app.bench.layout.wires)
        self.assertEqual(guide.wire_index, 1)
        self.assertFalse(app.bench.nets.powered)
        self.assertIsNone(app.bench.pending)
        self.click(SKIP_WIRING.center)  # Skip remaining wiring for the Pico.
        self.assertEqual(guide.index, 1)
        self.assertEqual(app.bench.nets.powered, {"P1"})
        self.click(CARD.center)
        self.click(guide.target.center)
        self.click(guide.point(guide.next_end))
        self.click((1120, 672))  # Skip tutorial with a half-finished wire.
        self.assertIsNone(app.lesson)
        self.assertIsNone(app.bench.pending)
        self.assertEqual(len(app.board), 8)
        self.assertEqual(app.bench.nets.powered, set(app.board))

    def test_guide_jumps_points_and_settings_persist(self):
        """Exercise the guide's movement and verify preferences survive a restart."""
        app = self.app
        app.demo()
        guide = app.lesson
        self.assertEqual(guide.position, HOME)
        for _ in range(15):
            app.advance(.1)
        self.assertEqual(guide.destination, PART)
        self.assertNotEqual(guide.position, PART)
        app.advance(.9)
        self.assertEqual(guide.position, PART)
        self.click(CARD.center)
        app.advance(.26)
        app.draw()
        self.assertLess(guide.position[1], min(PART[1], guide.by_target[1]))
        app.advance(.3)
        self.assertEqual(guide.destination, guide.by_target)
        self.click(guide.target.center)
        app.advance(.4)
        self.assertTrue(guide.face_left)
        self.assertGreater(guide.position[0], guide.point(guide.next_end)[0])
        self.click(SKIP_WIRING.center)
        self.click(CARD.center)
        self.click(guide.target.center)
        self.click(guide.point(guide.next_end))
        app.advance(.4)
        self.assertFalse(guide.face_left)
        self.assertLess(guide.position[0], guide.point(guide.next_end)[0])
        self.click((1237, 46))
        self.assertTrue(app.settings_open)
        self.click((1130, 607))  # No tutorial click-through.
        self.assertEqual(guide.wire_index, 0)
        self.click((1180, 504))  # Reduced motion
        self.click((1180, 428))  # Double speed
        self.click((1180, 200))  # Component labels
        self.key(pg.K_ESCAPE)
        self.assertFalse(app.settings_open)
        app.advance(3)
        self.assertEqual(guide.position, HOME)
        self.assertTrue(app.canvas.reduced_motion)
        again = Workbench(self.surface, self.catalog, app.output_dir)
        self.assertEqual(again.settings, app.settings)
        self.assertFalse(again.settings["labels"])
        self.click((1134, 676))
        app.start_test()
        self.assertEqual(app.speed, 2)
        self.click((1237, 46))
        app.advance(1)
        self.assertEqual(app.elapsed, 0)
        self.click((1180, 140))
        app.advance(1)
        self.assertEqual(app.elapsed, 2)

    def test_blocked_run_keeps_the_error_panel_steady_with_reduced_motion(self):
        """Keep the warning readable through the same playback ticks and inputs."""
        app = self.app

        def panel_color():
            """Sample the feedback panel away from the text and border."""
            app.draw()
            return self.surface.get_at((1245, 750))

        self.click((640, 584))
        self.click((883, 607))
        error = app.error
        self.assertIn("The board is empty", error)
        first = panel_color()
        app.advance(0.6)
        self.assertNotEqual(panel_color(), first)

        preferences.toggle(app, "reduced_motion")
        self.assertTrue(app.settings["reduced_motion"])
        self.click((883, 607))
        first = panel_color()
        app.advance(0.6)
        self.assertEqual(panel_color(), first)
        app.advance(3)
        self.assertEqual(panel_color(), first)
        self.assertEqual(app.error, error)

    def test_lost_ground_and_actual_load_changes(self):
        """Recompute the connected load and block simulation when ground is missing."""
        app = self.app
        app.pico_example()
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
        """Add an LED on shared strips and verify its extra load shortens runtime."""
        app = self.app
        app.pico_example()
        base = self.results()[0]
        self.add("D2", "Kingbright WP7113ID", (0, 25, 8))
        result = self.results()[0]
        self.assertAlmostEqual(result.load_w - base.load_w, 0.0165)
        self.assertLess(result.runtime_h, base.runtime_h)
        self.assertFalse(app.board.wiring.fits(app.board, "led", (0, 25, 7)))

    def test_two_leds_and_a_resistor_in_series_on_five_volts(self):
        """Check common branch current and reject a rail below the combined LED drop."""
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
        self.assertEqual(set(self.app.bench.incomplete), {"D1", "D2", "R1"})

    def test_low_voltage_lone_led_names_the_control_for_its_actual_supply(self):
        app = self.app
        app.create_board()
        self.add("P1", "Blue LED 5 mm", (0, 10, 2))
        self.jump(hole(0, 1, TOP_PLUS), pin_end("P1", "A"))
        self.jump(hole(0, 5, TOP_MINUS), pin_end("P1", "K"))
        app.supply = replace(app.supply, rail_v=1)
        app.bench.refresh()
        app.start_test()
        problem = "P1 needs more than 3.2 V. Driver supplies 1 V."
        self.assertEqual(app.bench.incomplete, {"P1": problem})
        self.assertEqual(app.error, f"{problem} Check the output in Battery setup.")

        app.save_feed("S1", Feed(voltage=2.2))
        app.start_test()
        problem = "P1 needs more than 3.2 V. Driver supplies 2.2 V."
        self.assertEqual(app.bench.incomplete, {"P1": problem})
        self.assertEqual(app.error, f"{problem} Check the output in Power supplies.")

        app.save_feed("S1", Feed(voltage=5))
        self.assertAlmostEqual(self.results()[0].load_w, .05)
        self.assertFalse(app.bench.incomplete)

    def test_an_under_voltage_series_branch_does_not_hide_a_working_parallel_load(self):
        app = self.app
        app.create_board()
        for ref, col in (("P1", 10), ("P2", 15), ("P3", 20)):
            self.add(ref, "Blue LED 5 mm", (0, col, 2))
        join = normalized_wire(pin_end("P1", "K"), pin_end("P2", "A"))
        app.board.wiring.wires.add(join)
        self.jump(hole(0, 1, TOP_PLUS), pin_end("P1", "A"))
        self.jump(pin_end("P2", "K"), hole(0, 5, TOP_MINUS))
        self.jump(hole(0, 7, TOP_PLUS), pin_end("P3", "A"))
        self.jump(pin_end("P3", "K"), hole(0, 10, TOP_MINUS))
        with self.assertRaisesRegex(ValueError, "6.4 V in series.*5 V.*Use separate branches"):
            self.results()
        b = app.bench
        self.assertEqual(b.nets.powered - b.incomplete.keys(), {"P3"})
        self.assertEqual(set(b.incomplete), {"P1", "P2"})
        self.assertEqual(b.describe("P1"), b.describe("P2"))

        app.board.wiring.wires.remove(join)
        self.jump(pin_end("P1", "K"), hole(0, 2, TOP_MINUS))
        self.jump(hole(0, 8, TOP_PLUS), pin_end("P2", "A"))
        self.assertAlmostEqual(self.results()[0].load_w, .15)
        self.assertFalse(b.incomplete)

    def test_led_duty_changes_only_the_idle_display_and_the_expected_load(self):
        app = self.app
        app.create_board()
        self.add("P1", "Blue LED 5 mm", (0, 10, 2))
        self.add("P2", "Kingbright WP7113ID", (0, 15, 2))
        for ref, col in (("P1", 1), ("P2", 6)):
            self.jump(hole(0, col, TOP_PLUS), pin_end(ref, "A"))
            self.jump(hole(0, col, TOP_MINUS), pin_end(ref, "K"))
        b, blue = app.bench, app.board["P1"].profile
        for duty, sleep_ma, expected_w in ((1, 0, .125), (.25, 0, .05), (0, 0, .025), (0, 2, .035), (1, 2, .125)):
            with self.subTest(duty=duty, sleep_ma=sleep_ma):
                app.update_part("P1", "Blue LED 5 mm", replace(blue, duty=duty, sleep_ma=sleep_ma))
                self.assertAlmostEqual(self.results()[0].load_w, expected_w)
                self.assertEqual(b.lit("P1"), duty > 0)
                self.assertTrue(b.lit("P2"))
                self.assertEqual(b.incomplete, {})
                self.assertEqual(b.power_summary({"P1", "P2"}), "2/2 powered" if duty else "2/2 connected · 1 idle")
                self.assertEqual("0% active" in b.describe("P1"), duty == 0)

    def test_zero_duty_in_series_idles_the_branch_and_keeps_faults_visible(self):
        app = self.app
        app.create_board()
        for ref, col in (("P1", 10), ("P2", 15), ("P3", 20)):
            self.add(ref, "Kingbright WP7113ID", (0, col, 2))
        rail, ground = hole(0, 1, TOP_PLUS), hole(0, 1, TOP_MINUS)
        self.jump(rail, pin_end("P1", "A"))
        self.jump(pin_end("P1", "K"), pin_end("P2", "A"))
        self.jump(pin_end("P2", "K"), ground)
        self.jump(hole(0, 7, TOP_PLUS), pin_end("P3", "A"))
        self.jump(pin_end("P3", "K"), hole(0, 10, TOP_MINUS))
        for ref, duty in (("P1", 1), ("P2", 0)):
            socket = app.board[ref]
            app.update_part(ref, socket.label, replace(socket.profile, duty=duty, sleep_ma=2))
        self.assertAlmostEqual(self.results()[0].load_w, .035)
        b = app.bench
        self.assertFalse(b.lit("P1"))
        self.assertFalse(b.lit("P2"))
        self.assertTrue(b.lit("P3"))
        self.assertEqual(b.power_summary({"P1", "P2", "P3"}), "3/3 connected · 2 idle")

        app.save_feed("S1", Feed(voltage=3.3))
        with self.assertRaisesRegex(ValueError, "3.8 V in series.*3.3 V"):
            self.results()
        self.assertEqual(b.power_summary({"P1", "P2", "P3"}), "1/3 powered")
        self.assertIn("3.8 V in series", b.describe("P2"))

        app.save_feed("S1", Feed())
        app.board.wiring.wires.remove(normalized_wire(pin_end("P2", "K"), ground))
        b.refresh()
        self.assertIn("needs a path", b.describe("P2"))
        self.assertNotIn("idle", b.describe("P2"))

    def test_reversed_led_diagnosis_follows_the_actual_complete_return_path(self):
        app = self.app
        app.create_board()
        b = app.bench
        b.layout.add_board()
        self.add("R1", "330 Ω resistor", (0, 9, 2))
        self.add("D1", "Kingbright WP7113ID", (1, 18, 7))
        hot, cold = hole(0, 6, TOP_PLUS), hole(0, 6, TOP_MINUS)
        r2 = pin_end("R1", "2")
        anode, cathode = pin_end("D1", "A"), pin_end("D1", "K")
        self.jump(hot, pin_end("R1", "1"))
        self.jump(r2, cathode)
        with self.assertRaisesRegex(ValueError, "Board 1.*R1.*complete rail-to-return branch"):
            self.results()
        b.choose_pin(anode)
        b.choose_pin(cold)
        diagnosis = "D1 LED is reversed. Connect A toward + and K toward −."
        self.assertEqual(app.notice, diagnosis)
        self.assertEqual(b.incomplete["R1"], f"Board 2 · {diagnosis}")
        app.start_test()
        self.assertEqual(app.error, f"Board 2 · {diagnosis}")
        self.assertFalse(b.nets.power_led_on("D1"))

        b.layout.set_feed("S1", Feed(voltage=1.5))
        with self.assertRaisesRegex(ValueError, "complete rail-to-return branch"):
            self.results()
        b.layout.set_feed("S1", Feed())
        self.jump(hot, cold)
        with self.assertRaisesRegex(ValueError, "Power is shorted to return"):
            self.results()

        for a, z in ((hot, cold), (r2, cathode), (anode, cold)):
            b.layout.wires.remove(normalized_wire(a, z))
        self.jump(r2, anode)
        self.jump(cathode, cold)
        case = self.results()[0]
        self.assertTrue(b.nets.power_led_on("D1"))
        self.assertAlmostEqual(case.components[0].active_ma, (5 - 1.9) / 330 * 1000)

    def test_sources_rails_rotation_and_legacy_save(self):
        """Preserve migrated supply leads, extended boards and rotated parts on save."""
        app = self.app
        app.pico_example()
        layout = app.board.wiring
        old = layout.encoded()
        del old["feeds"]
        old["jumpers"] = [w for w in old["jumpers"] if w[1][0] != "source"]
        migrated = Wiring.decode(old, app.board)
        self.assertTrue(Feed().leads("S1") <= migrated.wires)
        for i in range(1, 9):
            app.save_feed(f"X{i}", Feed(f"Rail {i}", i, True, 3.3))
        app.board.wiring.widths[0] = 60  # Existing extended boards retain their contacts.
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
        """Exercise selection and replacement across the editor's undo and redo stacks."""
        app = self.app
        app.pico_example()
        self.click((92, 669))
        app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=(260, 184), button=1))
        app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=(948, 518), button=1))
        self.assertEqual(app.bench.refs(), {"P1", "P2"})
        self.key(pg.K_x, pg.KMOD_CTRL)
        self.assertFalse(app.board)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(app.bench.refs(), {"P1", "P2"})
        self.key(pg.K_z, pg.KMOD_CTRL | pg.KMOD_SHIFT)
        self.assertFalse(app.board)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.key(pg.K_y, pg.KMOD_CTRL)
        self.assertFalse(app.board)
        self.key(pg.K_v, pg.KMOD_CTRL)
        self.assertEqual(len(app.board), 2)
        app.pico_example()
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
        """Keep pointer and wire hit testing aligned on a zoomed additional board."""
        app = self.app
        app.create_board()
        app.bench.add_board()
        bench = app.bench
        anchor = bench.camera.screen((bench.panels[1].centerx, SHELL.centery))
        previous = bench.camera.world(anchor)
        bench.zoom(1.6, anchor)
        self.assertLessEqual(max(abs(a - b) for a, b in zip(previous, bench.camera.world(anchor))), 1)
        self.click((95, 418))  # Arm the red LED from the library
        self.click(anchor)
        self.assertEqual(app.board.wiring.positions["P1"][0], 1)
        self.assertEqual(bench.hit(bench.point(bench.end_hole(pin_end("P1", "K")))), pin_end("P1", "K"))
        app.pico_example()
        app.draw()
        lead = normalized_wire(hole(0, 1, TOP_PLUS), pin_end("P1", "right0"))
        path = app.bench.routes[lead]
        point = path[len(path) // 2]
        app.bench.move_pointer(point)
        app.draw()
        self.assertEqual(app.bench.wire_at(point), lead)
        self.assertEqual(self.surface.get_at(point)[:3], (255, 197, 114))

    def test_shared_strips_series_parallel_and_optional_jumper(self):
        """Allow an optional jumper between contacts already joined by a strip."""
        app = self.app
        app.create_board()
        self.add("D1", "Kingbright WP7113ID", (0, 20, 1))
        self.add("D2", "Kingbright WP7113ID", (0, 21, 2))
        self.jump(hole(0, 0, TOP_PLUS), hole(0, 20, 4))
        self.jump(hole(0, 0, TOP_MINUS), hole(0, 22, 4))
        case = self.results()[0]
        self.assertEqual(app.bench.nets.series_parts, {"D1", "D2"})
        self.assertAlmostEqual(case.load_w, 0.025)
        a, b = pin_end("D1", "K"), pin_end("D2", "A")
        app.bench.choose_pin(a)
        app.bench.choose_pin(b)
        self.assertIn(normalized_wire(a, b), app.board.wiring.wires)
        self.assertEqual(case.load_w, self.results()[0].load_w)
        app.bench.remove_wire(normalized_wire(a, b))
        self.assertEqual(case.load_w, self.results()[0].load_w)
        app.board.wiring.positions["D2"] = (0, 20, 2)
        app.board.wiring.wires.remove(normalized_wire(hole(0, 0, TOP_MINUS), hole(0, 22, 4)))
        self.jump(hole(0, 0, TOP_MINUS), hole(0, 21, 4))
        self.assertAlmostEqual(self.results()[0].load_w, 0.050)
        app.board.wiring.positions["D2"] = (0, 20, 7)
        with self.assertRaisesRegex(ValueError, "D2"):
            self.results()

    def test_separate_boards_cross_jumpers_confirmation_and_restore(self):
        """Protect occupied boards during removal and restore cross-board wiring."""
        app = self.app
        app.create_board()
        bench = app.bench
        self.click((740, 704))
        self.assertEqual(bench.layout.page_ids(), [0, 1])
        self.assertTrue(all(bench.camera.crop.contains(panel) for panel in bench.panels.values()))
        self.add("D1", "Kingbright WP7113ID", (1, 4, 2))
        for row, col in ((TOP_PLUS, 4), (TOP_MINUS, 5)):
            self.jump(hole(1, 0, row), hole(1, col, 3))
        with self.assertRaisesRegex(ValueError, "D1"):
            self.results()
        for row in (TOP_PLUS, TOP_MINUS):
            for page in (0, 1):
                contact = hole(page, 0, row)
                self.click(bench.camera.screen(bench.point(contact)))
        self.assertIn("D1", bench.nets.powered)
        saved = deepcopy(app.board.wiring.encoded())
        self.click((830, 705))
        self.assertTrue(app.dialogs.open)
        app.dialogs.window.kill()  # Dismiss without confirmation.
        self.assertEqual(app.design()[1].encoded(), saved)
        self.click((830, 705))
        dialog = app.dialogs.window
        dialog.kill()
        app.event(pg.event.Event(gui.UI_CONFIRMATION_DIALOG_CONFIRMED, ui_element=dialog))
        self.assertEqual(bench.layout.page_ids(), [0])
        self.assertEqual(bench.layout.wires, Feed().leads("S1"))
        self.assertNotIn("D1", app.board)
        app.edits.history()
        self.assertEqual(app.board.wiring.encoded(), saved)
        app.bench.add_board()
        app.save()
        restored, _, _ = read_board(app.save_path)
        self.assertEqual(restored.wiring.page_ids(), [0, 1, 2])

    def test_fit_many_boards_and_select_last(self):
        """Keep the last board clickable after fitting a large layout in the editor."""
        app = self.app
        app.create_board()
        for i in range(9):
            app.bench.add_board()
        bench = app.bench
        self.assertTrue(bench.camera.crop.contains(bench.area))
        last = bench.layout.page_ids()[-1]
        point = bench.camera.screen(bench.point(hole(last, 12, 3)))
        self.click(point)
        self.assertEqual(bench.pending, hole(last, 12, 3))

    def test_mouse_wheel_and_middle_drag(self):
        """Handle one zoom per wheel notch and pan while the middle button is held."""
        app = self.app
        app.create_board()
        bench = app.bench
        anchor = (SHELL.centerx + 60, SHELL.centery - 40)

        def motion(point):
            """Move the pointer with the middle button held down."""
            app.event(pg.event.Event(pg.MOUSEMOTION, pos=point, rel=(0, 0), buttons=(0, 1, 0)))

        motion(anchor)
        before = bench.camera.world(anchor)
        app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=1))
        # SDL can also emit the legacy button event for the same notch.
        self.click(anchor, 4)
        self.assertEqual(bench.camera.zoom, 1.25)
        self.assertEqual(before, bench.camera.world(anchor))
        moved = (anchor[0] + 55, anchor[1] + 30)
        app.event(pg.event.Event(pg.MOUSEBUTTONDOWN, pos=anchor, button=2))
        motion(moved)
        self.assertEqual(before, bench.camera.world(moved))
        app.event(pg.event.Event(pg.MOUSEBUTTONUP, pos=moved, button=2))
        crop = bench.camera.crop.copy()
        motion(anchor)
        self.assertEqual(bench.camera.crop, crop)
        app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=-1))
        self.assertEqual(bench.camera.zoom, 1)
        self.assertFalse(bench.refs() or bench.pending)
        self.assertEqual(bench.layout.wires, Feed().leads("S1"))

    def test_recommendation_and_single_pack_graph_when_none_qualifies(self):
        """Plot only the chosen pack and export no pick when the catalog falls short."""
        app = self.app
        app.pico_example()
        app.target = 1
        app.supply = replace(app.supply, product="Adafruit #1578", capacity_mah=500)
        app.start_test()
        first, recommended = app.chart.results
        self.assertEqual(first.supply, recommended.supply)
        self.assertEqual(first.runtime_h, recommended.runtime_h)
        self.click((1100, 591))
        self.assertIsNone(app.canvas.press_point)
        app.back()
        app.target = 100000
        app.start_test()
        self.assertEqual(len(app.chart.results), 1)
        app.advance(TEST_SECONDS)
        self.assertEqual(app.hours, app.chart.results[0].runtime_h)
        self.assertLess(app.hours, app.target)
        self.assertLess(app.chart.axes.get_xlim()[1], app.target)
        self.click((1100, 591))
        self.assertIsNone(app.canvas.press_point)
        app.export()
        report = json.loads(next(app.output_dir.glob("run-*/results.json")).read_text())
        self.assertIsNone(report["Recommended"]["product"])
        app.show_batteries()
        app.draw()
        self.assertEqual(app.pack_key, "Adafruit #1578")

    def test_demo_battery_drains_while_recommended_pack_reaches_96_hours(self):
        """Compare demo packs at equal load and apply the one that lasts 96 hours."""
        app = self.app
        app.demo()
        app.lesson.finish()
        app.choose_pack("Spektrum 3S", BATTERIES["Spektrum 3S"])
        app.start_test()
        chosen, pick = app.chart.results
        self.assertAlmostEqual(chosen.load_w, .60093188)
        self.assertAlmostEqual(chosen.runtime_h, 36.57, places=2)
        self.assertEqual(pick.supply.product, "Spektrum 3S Pro")
        self.assertGreater(pick.runtime_h, 96)
        self.assertEqual(pick.power_w, chosen.power_w)
        self.assertIn("64.10 Wh", app.recommendation[0])
        app.draw()
        full = self.surface.get_at((1145, 65))
        app.advance(TEST_SECONDS * .5)
        self.assertEqual(chosen.remaining_wh(app.hours), 0)
        self.assertGreater(pick.remaining_wh(app.hours), 0)
        with patch.object(app.canvas, "text", wraps=app.canvas.text) as labels:
            app.draw()
        self.assertNotEqual(full, self.surface.get_at((1145, 65)))
        texts = [call.args[0] for call in labels.call_args_list]
        self.assertIn("Empty at 36.57 h", texts)
        self.assertIn("P8 5 V cooling fan", texts)
        self.click((1100, 591))
        self.assertEqual(app.supply, pick.supply)
        self.assertEqual(len(app.chart.series), 1)

    def test_graph_hover_shows_each_packs_remaining_energy_without_seeking(self):
        """Display watt-hours and percent at the cursor without moving playback."""
        app = self.app
        app.pico_example()
        app.start_test()
        app.advance(1)
        app.pause()
        chosen, pick = app.chart.series

        def hover(hours):
            """Move to a simulation time on the chart and collect the rendered labels."""
            x, _ = app.chart.axes.transData.transform((hours, 0))
            pos = PLOT_RECT.left + round(x), PLOT_RECT.centery
            app.event(pg.event.Event(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0)))
            with patch.object(app.canvas, "text") as text:
                app.draw_runtime_plot()
            return [call.args[0] for call in text.call_args_list]

        self.assertIn("8.325 Wh  ·  100.0%", hover(0))
        values = hover(app.target)
        self.assertIn("Forecast 96.00 h", values)
        for case in (chosen, pick):
            wh = case.remaining_wh(app.target)
            self.assertIn(f"{wh:,.3f} Wh  ·  {wh / case.usable_wh:.1%}", values)
        self.assertEqual(app.elapsed, 1)
        self.assertTrue(app.paused)
        app.pause()
        app.advance(TEST_SECONDS)
        self.assertEqual(hover(pick.runtime_h).count("0.000 Wh  ·  0.0%"), 1)
        self.assertEqual(hover(chosen.runtime_h).count("0.000 Wh  ·  0.0%"), 2)
        self.assertEqual(hover(-1), [])
        self.click((1100, 591))
        self.assertEqual(hover(0).count("6.660 Wh  ·  100.0%"), 1)
        app.event(pg.event.Event(pg.WINDOWLEAVE))
        self.assertIsNone(app.graph_pointer)

    def test_apply_recommendation_from_finished_results(self):
        """Adopt the recommended pack after playback and verify it survives a reload."""
        app = self.app
        app.pico_example()
        app.start_test()
        app.advance(TEST_SECONDS)
        first, pick = app.chart.results
        self.assertNotEqual(first.supply, pick.supply)
        self.assertIn(f"{pick.runtime_h:,.2f} h", app.recommendation[1])
        self.assertIn("mA peak", app.recommendation[2])
        self.click((1100, 591))
        self.assertEqual(app.view, "graph")
        self.assertEqual(app.supply, pick.supply)
        self.assertEqual(app.elapsed, TEST_SECONDS)
        self.assertEqual(app.chart.results[0].runtime_h, pick.runtime_h)
        self.assertEqual(app.chart.results[0].power_w, first.power_w)
        self.assertEqual(len(app.chart.lines), 1)
        self.assertEqual(app.canvas.press_point, (1100, 591))
        app.advance(.3)
        self.assertIsNone(app.canvas.press_point)
        app.back()
        app.save()
        app.restore()
        self.assertEqual(app.supply, pick.supply)

    def test_apply_while_paused_keeps_progress_and_can_be_undone(self):
        """Preserve paused progress through a battery change and support undo."""
        app = self.app
        app.pico_example()
        app.start_test()
        first, pick = app.chart.results
        self.click((620, 683))
        app.advance(1)
        self.click((740, 683))
        self.click((1100, 591))
        app.advance(.3)
        self.assertTrue(app.paused)
        self.assertEqual((app.speed, app.elapsed), (2, 2))
        self.assertIsNone(app.canvas.press_point)
        self.assertEqual(app.supply, pick.supply)
        app.back()
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(app.supply, first.supply)

    def test_use_pack_from_library_updates_runtime_and_keeps_rail(self):
        """Recalculate runtime without replacing the regulated rail voltage."""
        app = self.app
        app.pico_example()
        app.start_test()
        initially = app.chart.results[0]
        app.show_batteries()
        self.click((160,511))  # Spektrum 3S product card.
        self.click((160,653))  # Test with this pack.
        self.assertEqual(app.view, "graph")
        self.assertEqual(app.supply.product, "Spektrum 3S")
        self.assertEqual(app.supply.rail_v, initially.supply.rail_v)
        self.assertEqual(app.chart.results[0].load_w, initially.load_w)
        self.assertGreater(app.chart.results[0].runtime_h, initially.runtime_h)

    def test_older_design_uses_saved_baseline_schedule(self):
        """Migrate the original load schedule from a two-scenario save."""
        app = self.app
        app.pico_example()
        app.save()
        raw = json.loads(app.save_path.read_text())
        chosen = raw.pop("battery")
        chosen.pop("product")
        raw["supplies"] = [chosen, {**chosen, "capacity_mah": 50}]
        for socket in raw["sockets"].values():
            p = socket["profile"]
            p["baseline_duty"], p["alternative_duty"] = p.pop("duty"), 0
        app.save_path.write_text(json.dumps(raw))
        app.restore()
        self.assertEqual(app.supply.product, "Adafruit #328")
        first, other = self.results()
        self.assertEqual(first.components, other.components)
        self.assertEqual(first.power_w, other.power_w)
        self.assertTrue(all(part.duty > 0 for part in first.components))
        app.save()
        self.assertNotIn("supplies", json.loads(app.save_path.read_text()))

    def test_resistor_bands_follow_preset_and_edited_value(self):
        """Match color bands to both catalog and edited resistance values."""
        for ohms, colors in (
            (220, "red red black black brown"),
            (330, "orange orange black black brown"),
            (1000, "brown black black brown brown"),
            (10000, "brown black black red brown"),
            (47.5, "yellow violet green gold brown"),
        ):
            bands = tuple(colors.split())
            self.assertEqual(resistor_bands(ohms), bands)
            image, _ = component_image("resistor", True, ohms=ohms)
            actual = [image.get_at((x, 12)) for x in (20, 28, 36, 44, 57)]
            self.assertEqual(actual, [pg.Color(BAND_COLORS[name]) for name in bands])
        self.assertFalse(resistor_bands(1234.56))
        app = self.app
        app.create_board()
        self.add("R1", "220 Ω resistor", (0, 3, 3))
        app.bench.refresh()
        app.dialogs.edit(app, "R1")
        app.dialogs.fields["ohms"].set_text("4700")
        button = next(w for w in app.dialogs.actions if w.text == "Save resistance")
        app.event(pg.event.Event(gui.UI_BUTTON_PRESSED, ui_element=button))
        self.assertEqual(
            resistor_bands(app.board["R1"].profile.ohms), ("yellow", "violet", "black", "brown", "brown")
        )

    def test_tooltips_and_multicell_batteries(self):
        """Check toolbar explanations and compare runtime for multicell packs."""
        app = self.app
        app.pico_example()
        for x, y, label in (
            (42, 670, "Rotate"),
            (92, 670, "Box select"),
            (143, 670, "Delete"),
            (198, 670, "Undo"),
            (246, 670, "Redo"),
            (303, 670, "Paste"),
            (920, 705, "Zoom out"),
            (966, 705, "Zoom in"),
        ):
            app.bench.move_pointer((x, y))
            with patch.object(app.canvas, "text", wraps=app.canvas.text) as paint:
                app.draw()
                self.assertIn(label, [call.args[0] for call in paint.call_args_list])
        for name, voltage in (("Spektrum 2S", 7.4), ("Spektrum 3S", 11.1)):
            app.dialogs.supply(app)
            app.dialogs.set_battery(name)
            button = next(w for w in app.dialogs.actions if w.text == "Save setup")
            app.event(pg.event.Event(gui.UI_BUTTON_PRESSED, ui_element=button))
            self.assertEqual((app.supply.battery_v, app.supply.rail_v), (voltage, 5))
        case = self.results()[0]
        self.assertAlmostEqual(
            assess(BATTERIES["Spektrum 3S"], case).hours / assess(BATTERIES["Spektrum 2S"], case).hours, 1.5
        )

    def test_series_and_parallel_wiring_commands(self):
        """Exercise both ways of joining selected parts from the workbench."""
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
        """Check battery fit details and the accelerated playback controls."""
        app = self.app
        app.pico_example()
        self.click((326, 609))
        self.assertTrue(app.dialogs.open)
        widget = next(w for w in app.dialogs.actions if w.text == "Got it")
        app.event(pg.event.Event(gui.UI_BUTTON_PRESSED, ui_element=widget))
        self.assertFalse(app.dialogs.open)
        app.start_test()
        self.click((620, 683))
        app.advance(2)
        self.assertEqual(app.elapsed, 4)
        app.advance(TEST_SECONDS)
        self.click((1111, 683))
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
        """Keep setup edits intact while opening source settings and help."""
        app = self.app
        app.pico_example()

        def press(text):
            """Activate the dialog button with the requested visible label."""
            button = next(w for w in app.dialogs.actions if w.text == text)
            app.event(pg.event.Event(gui.UI_BUTTON_PRESSED, ui_element=button))

        self.click((352, 133))
        self.click((358, 601))  # Select the bottom pair in the diagram.
        self.click((878, 578))  # Connect a new output.
        self.click((848, 603))  # Edit output details.
        app.dialogs.fields["name"].set_text("Sensor rail")
        app.dialogs.fields["voltage"].set_text("3.3")
        press("Save output")
        self.assertEqual(app.board.wiring.feeds["S2"], Feed("Sensor rail", 0, True, 3.3))
        self.assertTrue(Feed("Sensor rail", 0, True).leads("S2") <= app.board.wiring.wires)
        self.click((1120, 133))
        self.click((736, 133))
        app.dialogs.fields["target"].set_text("36")
        press("How batteries are compared")
        press("Got it")
        self.assertTrue(app.dialogs.open)
        self.assertEqual(app.dialogs.fields["target"].get_text(), "36")
        press("Save setup")
        self.assertEqual(app.target, 36)
        app.edits.history()
        self.assertEqual(app.target, 96)

    def test_series_resistors_in_parallel_with_other_load(self):
        """Add the series branch's power to that of the existing parallel load."""
        app = self.app
        app.pico_example()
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
        """Build a 3.3 V ESP32 fixture with an indicator driven by GPIO13."""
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
        app.supply = replace(app.supply, rail_v=3.3)
        app.bench.refresh()
        return app

    def test_esp32_direct_header_and_gpio13_on_both_scenarios(self):
        """Verify direct 3V3 operation for both packs and reject a 5 V feed there."""
        app = self.esp32_led()
        self.assertEqual(app.bench.nets.powered, {"P1", "P2"})
        self.assertIn("powered via 3V3", app.bench.describe("P1"))
        self.assertFalse(app.bench.nets.power_led_on("P1"))
        self.assertTrue(app.bench.nets.power_led_on("P2"))
        for case in self.results():
            esp, led = case.components
            self.assertEqual((esp.rail_v, led.rail_v), (3.3, 3.3))
            self.assertAlmostEqual(case.load_w, (esp.average_ma() + led.average_ma()) * 3.3 / 1000)
        app.supply = replace(app.supply, rail_v=5)
        app.start_test()
        self.assertIn("3V3 pin sees 5 V", app.error)
        self.assertIsNone(app.chart)
        app.save_feed("S1", Feed(voltage=3.3))
        app.start_test()
        self.assertEqual(app.view, "graph")

    def test_esp32_wrong_header_dual_feed_and_ground(self):
        """Reject wrong-voltage, dual-supply and missing-ground ESP32 connections."""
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
