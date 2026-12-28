"""Operation of the battery planner and its guided build in the real game layout."""

import os
from copy import deepcopy
from dataclasses import replace
from itertools import pairwise
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

from battery_quest.common.console import SIZE, font
from battery_quest.common.wiring import LOWER_PLUS, TOP_MINUS, TOP_PLUS, Feed, hole, normalized_wire, pin_end
from battery_quest.planner.breadboard import load_catalog
from battery_quest.workbench import board_workspace, join_preview, planner_window as window, supply_controls
from battery_quest.workbench import workbench_ui as ui
from battery_quest.workbench.exit_prompt import CHOICES, PANEL_BOX
from battery_quest.workbench.bench_view import SHELL
from battery_quest.workbench.chip_view import signals
from battery_quest.workbench.game import Workbench
from battery_quest.workbench.pin_map import BACK as PIN_BACK, SOCKETS, SPARE, keys as pin_boxes, shared_strip
from battery_quest.workbench.preferences import BAR as SETTINGS_BAR
from battery_quest.workbench.supply_controls import FIND, LABELS as RAIL_LABELS
from battery_quest.workbench.runtime_controls import BACK as RUNTIME_BACK, PLOT_RECT, POINT, TEST_SECONDS, reading_label
from battery_quest.workbench.setup_art import SHORT, action_rect
from battery_quest.workbench.tutorial import CARD, CONTACTS, GUIDED, LIST, STEPS
from battery_quest.workbench.wire_cursor import stops


class PlannerWindowFixture(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.init()
        font.cache_clear()
        cls.screen = pg.display.set_mode(SIZE)
        cls.catalog = load_catalog()

    @classmethod
    def tearDownClass(cls):
        pg.quit()

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.app = Workbench(self.screen, self.catalog, Path(folder.name))
        self.app.attach_window()
        self.app.create_board()
        self.draw()

    def draw(self, dt=.3):
        self.app.advance(dt)
        self.app.manager.update(dt)
        self.app.present(dt)

    def send(self, kind, **attributes):
        self.app.event(pg.event.Event(kind, **attributes))

    def move(self, pos):
        self.send(pg.MOUSEMOTION, pos=pos, rel=(0, 0), buttons=(0, 0, 0))

    def click(self, pos, button=1):
        self.move(pos)
        self.send(pg.MOUSEBUTTONDOWN, pos=pos, button=button)
        self.send(pg.MOUSEBUTTONUP, pos=pos, button=button)
        self.draw()

    def key(self, key, mod=0, dt=.3):
        self.send(pg.KEYDOWN, key=key, mod=mod)
        self.draw(dt)

    def point(self, h):
        b = self.app.bench
        return b.camera.screen(b.point(h))


class PlannerWindowChecks(PlannerWindowFixture):
    def test_idle_board_keeps_controls_discoverable_without_repeating_their_instructions(self):
        app = self.app

        def captions():
            with patch.object(app.canvas, "text", wraps=app.canvas.text) as drawn:
                self.draw()
            return [call.args[0] for call in drawn.call_args_list if call.args[0]]

        frame = app.bench.camera.frame.copy()
        blank = captions()
        self.assertTrue(any("0/0 powered" in text for text in blank))
        for rect, tip in ((window.PARTS, "F2"), (window.GUIDE, "wiring guide"),
                          (window.AIM, "two contacts"), (window.FIT, "pan")):
            self.assertTrue(any(box == rect for box, _ in app.canvas.targets))
            self.move(rect.center)
            self.assertTrue(any(tip in text for text in captions()), tip)
        self.move((8, 6))
        self.assertEqual(captions(), blank)
        self.assertFalse(any("wire" in text.lower() or "zoom" in text.lower() for text in blank))
        self.click(self.point(hole(0, 0, 0)))
        self.move(window.FIT.center)
        self.assertTrue(any("Pick the other end" in text for text in captions()))
        self.key(pg.K_ESCAPE)
        self.move((8, 6))
        self.assertEqual(captions(), blank)
        self.assertEqual(app.bench.camera.frame, frame)
        self.key(pg.K_F2)
        self.assertTrue(app.planner.panels)
        docked = captions()
        self.assertNotIn(ui.CAMERA_HINT, docked)
        self.move(ui.FIT_BOARDS.center)
        self.assertIn(ui.CAMERA_HINT, captions())
        self.move((8, 6))
        self.assertEqual(captions(), docked)

    def test_loaded_board_keeps_save_and_fault_feedback_when_the_idle_hint_is_clear(self):
        app = self.app
        app.pico_example()
        self.assertTrue(app.save())
        saved = app.save_path.read_bytes()
        app.open_sandbox()
        self.draw()
        self.assertEqual(app.notice, "Saved breadboard loaded.")
        self.assertFalse(app.bench.incomplete)
        self.key(pg.K_TAB)
        self.assertEqual(app.bench.selected, "P1")
        self.assertTrue(any(box == window.AIM_COMPACT for box, _ in app.canvas.targets))
        self.move(window.AIM_COMPACT.center)
        with patch.object(app.canvas, "text", wraps=app.canvas.text) as drawn:
            self.draw()
        self.assertTrue(any("click two contacts" in call.args[0] for call in drawn.call_args_list if call.args[0]))
        self.click(window.TEST.center)
        self.assertEqual(app.view, "graph")
        self.key(pg.K_ESCAPE)
        self.assertEqual((app.view, app.notice), ("editor", ""))
        self.click(self.point(hole(0, 3, TOP_PLUS)))
        self.click(self.point(hole(0, 3, TOP_MINUS)))
        self.assertTrue(app.bench.nets.shorted)
        self.assertIn("Undo", app.notice)
        self.click(window.HISTORY[0].center)
        self.assertFalse(app.bench.nets.shorted)
        self.assertEqual(app.save_path.read_bytes(), saved)

    def test_run_test_button_keeps_the_held_jumper_until_the_player_cancels(self):
        app = self.app
        app.pico_example()
        self.draw()
        b = app.bench
        self.click(self.point(hole(0, 0, 0)))
        held = b.pending
        self.assertIsNotNone(held)
        before, depth = deepcopy(app.design()), len(app.edits.past)
        self.key(pg.K_t)
        self.assertEqual(app.notice, "Finish the current edit or press Esc first.")
        self.assertEqual(b.pending, held)
        self.click(window.TEST.center)
        self.assertEqual(app.view, "editor")
        self.assertEqual(b.pending, held)
        self.assertIsNone(app.chart)
        self.assertEqual((app.design(), len(app.edits.past)), (before, depth))
        with patch.object(app.canvas, "button", wraps=app.canvas.button) as buttons:
            self.draw()
        control, = [call for call in buttons.call_args_list if call.args[0] == window.TEST]
        self.assertTrue(control.kwargs["muted"])
        self.key(pg.K_ESCAPE)
        self.assertIsNone(b.pending)
        self.click(window.TEST.center)
        self.assertEqual(app.view, "graph")
        self.assertIsNotNone(app.chart)

    def test_aim_across_rail_gaps_real_pin_clicks_and_both_supply_jacks(self):
        b = self.app.bench
        start = hole(0, 5, 0)
        self.move(self.point(start))
        self.key(pg.K_w)
        self.assertEqual(b.cursor.target, start)
        for key, col, row in ((pg.K_UP, 4, TOP_MINUS), (pg.K_UP, 4, TOP_PLUS),
                              (pg.K_DOWN, 4, TOP_MINUS), (pg.K_DOWN, 5, 0)):
            self.key(key)
            self.assertEqual(b.cursor.target, hole(0, col, row))
        self.key(pg.K_UP)
        self.key(pg.K_RIGHT)
        self.assertEqual(b.cursor.target, hole(0, 6, TOP_MINUS))
        self.key(pg.K_TAB)
        self.assertEqual(b.cursor.target, hole(0, 28, TOP_MINUS))
        self.key(pg.K_RIGHT)
        self.assertEqual(b.cursor.target, ("source", "S1", "-"))
        self.key(pg.K_UP)
        self.assertEqual(b.cursor.target, ("source", "S1", "+"))
        self.key(pg.K_RETURN)
        self.key(pg.K_LEFT)
        self.assertIn("Existing wire", b.preview_text)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(b.selected_wire, normalized_wire(("source", "S1", "+"), hole(0, 28, TOP_PLUS)))
        self.assertIsNone(b.cursor.target)
        self.key(pg.K_DELETE)
        self.assertEqual(len(b.layout.wires), 1)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(len(self.app.bench.layout.wires), 2)

    def test_cursor_preview_shows_supply_short_without_changing_circuit(self):
        b = self.app.bench
        before = deepcopy(self.app.design())
        self.click(window.AIM.center)
        self.assertEqual(b.cursor.target, hole(0, 0, TOP_PLUS))
        self.key(pg.K_RETURN)
        self.key(pg.K_DOWN)
        self.assertIn("short", b.preview_text)
        self.assertFalse(b.nets.shorted)
        self.assertEqual(self.app.design(), before)
        self.assertFalse(self.app.edits.past)
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        self.key(pg.K_g)
        self.key(pg.K_t)
        self.assertTrue(b.pending)
        self.assertFalse(self.app.lesson or self.app.chart)
        self.key(pg.K_RETURN)
        self.assertTrue(b.nets.shorted)
        self.assertEqual(len(self.app.edits.past), 1)
        self.key(pg.K_z, pg.KMOD_CTRL)
        b = self.app.bench
        self.assertFalse(b.nets.shorted)
        self.assertEqual(b.cursor.target, hole(0, 0, TOP_MINUS))
        self.assertEqual(self.app.design(), before)
        self.key(pg.K_ESCAPE)
        self.assertFalse(b.cursor.target or b.pending)

    def test_cursor_carries_wire_across_nonconsecutive_boards_and_color_menu(self):
        b = self.app.bench
        b.layout.set_feed("S2", Feed("Other", 4))
        b.refresh()
        b.fit_all()
        self.click(window.AIM.center)
        self.key(pg.K_RETURN)
        self.key(pg.K_PAGEDOWN)
        self.assertEqual((b.pending, b.cursor.target), (hole(0, 0, TOP_PLUS), hole(4, 0, TOP_PLUS)))
        self.assertIn("From B1 / supply +", self.app.notice)
        self.assertIn("two supplies", b.preview_text)
        self.key(pg.K_PAGEDOWN)
        self.assertEqual(b.layout.page_ids(), [0, 4])
        self.key(pg.K_c)
        self.key(pg.K_6)
        self.assertEqual(b.ink, "Violet")
        self.assertEqual(b.cursor.target, hole(4, 0, TOP_PLUS))
        self.key(pg.K_DOWN)
        self.key(pg.K_DOWN)
        self.assertEqual(b.preview_text, "Connect wire")
        self.key(pg.K_F2)
        self.key(pg.K_RETURN)
        wire = normalized_wire(hole(0, 0, TOP_PLUS), hole(4, 0, 0))
        self.assertEqual(b.layout.colors[wire], "Violet")
        self.assertTrue(b.motion.paths)
        self.key(pg.K_PAGEUP)
        self.assertEqual(b.cursor.target, hole(0, 0, 0))
        self.key(pg.K_RETURN)
        self.key(pg.K_DOWN)
        self.assertIn("Already linked", b.preview_text)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertFalse(b.pending)
        self.assertIn(wire, b.layout.wires)

    def test_wire_target_tracks_zoom_and_docking_then_yields_to_the_pointer(self):
        b = self.app.bench
        b.layout.widths[0] = 90
        b.refresh()
        self.move(self.point(hole(0, 28, 6)))
        self.key(pg.K_w)
        self.key(pg.K_RETURN)
        for _ in range(6):
            self.send(pg.MOUSEWHEEL, x=0, y=1)
        for _ in range(32):
            self.send(pg.KEYDOWN, key=pg.K_RIGHT, mod=0)
        self.assertEqual(b.cursor.target, hole(0, 60, 6))
        for delay in (.04, .06, .25):
            self.key(pg.K_F2, dt=delay)
            self.assertTrue(b.camera.frame.contains(pg.Rect(self.point(b.cursor.target), (1, 1)).inflate(20, 20)))
        self.assertEqual(b.pending, hole(0, 28, 6))
        end = hole(0, 59, 6)
        self.click(self.point(end))
        self.assertIsNone(b.cursor.target)
        self.assertIn(normalized_wire(hole(0, 28, 6), end), b.layout.wires)
        self.key(pg.K_s, pg.KMOD_CTRL)
        self.app.open_sandbox()
        self.draw()
        self.assertEqual(self.app.bench.layout.columns(0), 90)
        self.assertIn(normalized_wire(hole(0, 28, 6), end), self.app.bench.layout.wires)
        self.key(pg.K_f, pg.KMOD_CTRL)
        self.key(pg.K_w)
        self.assertTrue(self.app.search.is_focused)
        self.assertIsNone(self.app.bench.cursor.target)

    def test_keyboard_aim_on_zoomed_empty_holes_stays_near_the_center(self):
        b = self.app.bench
        b.zoom(3.5)
        self.draw()
        before = b.camera.crop.copy()
        self.key(pg.K_w)
        self.assertEqual(before, b.camera.crop)
        self.assertTrue(before.collidepoint(b.point(b.cursor.target)))

    def test_cursor_skips_covered_holes_and_preserves_selected_parts(self):
        self.key(pg.K_F2)
        self.click((125, 266))
        self.click((482, 369))
        b = self.app.bench
        ref = b.selected
        self.assertIn(ref, self.app.board)
        end = pin_end(ref, "right0")
        self.move(self.point(b.end_hole(end)))
        self.key(pg.K_w)
        self.assertEqual(b.cursor.target, end)
        self.key(pg.K_DELETE)
        self.assertIn(ref, self.app.board)
        self.key(pg.K_DOWN)
        self.assertEqual(b.cursor.target, pin_end(ref, "left0"))
        self.key(pg.K_UP)
        self.assertEqual(b.cursor.target, end)
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertIn(b.cursor.target, stops(b))
        self.send(pg.WINDOWFOCUSLOST)
        self.assertIsNone(b.cursor.target)

    def test_aim_and_loose_wire_move_visibly_then_stay_still_in_reduced_motion(self):
        b, c = self.app.bench, self.app.canvas
        for still in (False, True):
            c.reduced_motion = self.app.settings["reduced_motion"] = still
            self.move(self.point(hole(0, 3, 1)))
            self.key(pg.K_w)
            self.key(pg.K_RETURN)
            for _ in range(14):
                self.send(pg.KEYDOWN, key=pg.K_RIGHT, mod=0)
            hashes = set()
            for _ in range(8):
                self.draw(.04)
                hashes.add(hash(pg.image.tobytes(self.screen.subsurface(window.LARGE), "RGB")))
            self.assertEqual(len(hashes) == 1, still)
            self.assertEqual(b.pending, hole(0, 3, 1))
            self.assertEqual(len(b.layout.wires), 2)
            self.key(pg.K_ESCAPE)
            self.assertFalse(b.pending or b.cursor.target)

    def test_keyboard_wiring_guide_visits_both_contacts_before_running_the_test(self):
        self.key(pg.K_g)
        g, b = self.app.lesson, self.app.bench
        self.key(pg.K_RETURN)
        self.assertTrue(g.armed)
        self.send(pg.KEYDOWN, key=pg.K_RETURN, repeat=True, mod=0)
        self.assertFalse(self.app.board)
        self.key(pg.K_ESCAPE)
        self.assertFalse(g.armed)
        for i, step in enumerate(STEPS):
            self.assertEqual(g.index, i)
            self.key(pg.K_RETURN)
            self.key(pg.K_KP_ENTER)
            for j, lead in enumerate(step.leads):
                if j == 0:
                    self.key(pg.K_w)
                    self.key(pg.K_RETURN)
                    self.assertEqual(b.pending, lead[0])
                    self.key(pg.K_b)
                    self.key(pg.K_TAB)
                    self.key(pg.K_RETURN)
                    self.assertEqual((g.show_list, b.cursor.target, b.pending), (True, lead[0], lead[0]))
                    self.key(pg.K_ESCAPE)
                    self.key(pg.K_TAB)
                    self.assertEqual(b.cursor.target, lead[1])
                    self.key(pg.K_RETURN)
                elif j == 1:
                    self.click(CONTACTS[1].center)
                    self.assertEqual(b.pending, lead[1])
                    self.key(pg.K_1)
                else:
                    self.key(pg.K_KP2)
                    self.key(pg.K_KP1)
                self.assertIn(normalized_wire(*lead), b.layout.wires)
                self.assertFalse(b.pending or b.cursor.target)
        self.assertTrue(g.finished)
        self.assertEqual(len(b.nets.powered), 8)
        self.key(pg.K_RETURN)
        self.assertIsNone(self.app.lesson)
        self.key(pg.K_t)
        self.assertEqual(self.app.view, "graph")

    def start_chart(self):
        self.key(pg.K_g)
        self.click((1120, 672))
        self.key(pg.K_t, dt=.5)
        self.assertEqual(self.app.view, "graph")

    def test_runtime_wave_keeps_the_overcurrent_warning_and_battery_actions_visible(self):
        app = self.app
        app.pico_example()
        socket = app.board["P1"]
        app.update_part("P1", socket.label, replace(socket.profile, active_ma=360, sleep_ma=0, duty=.5))
        app.supply = replace(app.supply, product="Adafruit #1578", capacity_mah=500)
        app.target = 1.5
        self.draw()

        for shortcut, destination, area in (
            (pg.K_t, "graph", pg.Rect(694, 290, 242, 24)),
            (pg.K_b, "batteries", pg.Rect(742, 381, 326, 29)),
            (pg.K_ESCAPE, "graph", pg.Rect(1002, 580, 231, 30)),
            (pg.K_ESCAPE, "editor", pg.Rect(1002, 580, 231, 30)),
        ):
            self.key(shortcut, dt=.029)
            self.assertEqual(app.view, destination)
            if destination == "graph":
                self.assertEqual(app.chart.results[0].fit_status, "Exceeds current rating")
            for _ in range(2):
                self.assertIsNone(app.transition.area)
                self.assertEqual(app.transition.outgoing.get_alpha(), 64)
                visible = pg.image.tobytes(self.screen.subsurface(area), "RGB")
                app.draw()
                expected = self.screen.subsurface(area).copy()
                tint = pg.Surface(area.size, depth=32)
                tint.fill("#102a40")
                tint.set_alpha(64)
                expected.blit(tint, (0, 0))
                self.assertEqual(visible, pg.image.tobytes(expected, "RGB"), destination)
                self.draw(.029)
            self.draw(.43)

    def test_runtime_return_waits_for_the_board_before_wiring_or_adding_a_board(self):
        app = self.app
        start, finish = hole(0, 0, 9), hole(0, 5, 9)
        for mouse_back in (False, True):
            with self.subTest(mouse_back=mouse_back):
                app.pico_example()
                original = deepcopy(app.design())
                part = app.board["P1"]
                app.update_part("P1", part.label, replace(part.profile, duty=.6))
                self.draw()
                b = app.bench
                before, depth = deepcopy(app.design()), len(app.edits.past)
                self.key(pg.K_t, dt=.5)
                self.key(pg.K_SPACE)
                self.assertEqual((app.view, app.paused), ("graph", True))
                if mouse_back:
                    self.send(pg.MOUSEBUTTONDOWN, pos=RUNTIME_BACK.center, button=1)
                    self.send(pg.MOUSEBUTTONUP, pos=RUNTIME_BACK.center, button=1)
                else:
                    self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
                self.assertEqual(app.view, "editor")
                for h in (start, finish):
                    point = self.point(h)
                    self.assertTrue(PLOT_RECT.collidepoint(point))
                    self.move(point)
                    self.send(pg.MOUSEBUTTONDOWN, pos=point, button=1)
                    self.send(pg.MOUSEBUTTONUP, pos=point, button=1)
                self.assertEqual((app.design(), len(app.edits.past), b.pending), (before, depth, None))
                self.send(pg.KEYDOWN, key=pg.K_EQUALS, mod=0)
                self.assertEqual((app.design(), len(app.edits.past)), (before, depth))

                modifier = pg.KMOD_GUI if mouse_back else pg.KMOD_CTRL
                self.send(pg.KEYDOWN, key=pg.K_z, mod=modifier)
                self.assertEqual((app.design(), len(app.edits.past)), (original, depth - 1))
                redo_key, redo_mod = (pg.K_y, modifier) if mouse_back else (pg.K_z, modifier | pg.KMOD_SHIFT)
                self.send(pg.KEYDOWN, key=redo_key, mod=redo_mod)
                self.assertEqual((app.design(), len(app.edits.past)), (before, depth))
                b = app.bench
                self.draw(.025)
                self.click(self.point(start))
                self.assertEqual(b.pending, start)
                self.click(self.point(finish))
                self.assertIn(normalized_wire(start, finish), b.layout.wires)
                self.assertEqual(len(app.edits.past), depth + 1)
                self.key(pg.K_z, pg.KMOD_CTRL)
                self.assertEqual((app.design(), len(app.edits.past)), (before, depth))

    def test_runtime_return_ignores_delete_paste_and_file_drop_until_the_board_draws(self):
        app = self.app
        incoming = app.output_dir / "incoming.xml"
        incoming.write_text('<export><components><comp ref="R8"><value>330 Ω resistor</value>'
                            '</comp></components></export>', encoding="utf8")
        for kind, args, refs in (
            (pg.KEYDOWN, {"key": pg.K_BACKSPACE, "mod": pg.KMOD_CTRL}, {"P2"}),
            (pg.KEYDOWN, {"key": pg.K_v, "mod": pg.KMOD_CTRL}, {"P1", "P2", "P3"}),
            (pg.DROPFILE, {"file": str(incoming)}, {"P1", "P2"}),
        ):
            with self.subTest(kind=kind, args=args):
                app.pico_example()
                self.draw()
                self.key(pg.K_c, pg.KMOD_CTRL)
                self.assertIsNotNone(app.edits.clipboard)
                before, depth = deepcopy(app.design()), len(app.edits.past)
                self.key(pg.K_t, dt=.5)
                self.key(pg.K_SPACE)
                self.assertEqual((app.view, app.paused), ("graph", True))
                self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
                self.assertEqual(app.view, "editor")
                self.send(kind, **args)
                self.assertEqual((app.design(), len(app.edits.past), app.dialogs.open), (before, depth, False))

                self.draw(.025)
                self.send(kind, **args)
                self.assertEqual(set(app.board), refs)
                if kind == pg.DROPFILE:
                    self.assertEqual(app.dialogs.panel.kind, "import")
                    self.key(pg.K_ESCAPE)
                    self.assertEqual((app.design(), len(app.edits.past)), (before, depth))
                else:
                    self.assertEqual(len(app.edits.past), depth + 1)
                    self.key(pg.K_z, pg.KMOD_CTRL)
                    self.assertEqual((app.design(), len(app.edits.past)), (before, depth))

    def test_runtime_inspection_reaches_exact_goal_and_both_cutoffs_without_seeking(self):
        self.start_chart()
        app = self.app
        self.draw(.037)
        self.key(pg.K_SPACE)
        elapsed = app.elapsed
        self.assertEqual(app.last_frame, elapsed)
        first, other = app.chart.series
        expected = [(first.runtime_h, "Your pack empty"), (app.target, "Runtime goal"),
                    (other.runtime_h, "Recommended empty"), (0, "Full charge")]
        for t, meaning in expected:
            self.key(pg.K_TAB)
            self.assertEqual(app.hover_hours(), t)
            self.assertEqual(reading_label(app.chart, t), meaning)
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertEqual(app.read_hour, other.runtime_h)
        self.key(pg.K_LEFT)
        self.assertAlmostEqual(app.read_hour, other.runtime_h * .99)
        self.key(pg.K_HOME)
        self.key(pg.K_LEFT)
        self.assertEqual(app.read_hour, 0)
        self.key(pg.K_END)
        self.key(pg.K_RIGHT)
        self.assertEqual(app.read_hour, other.runtime_h)
        self.assertTrue(app.paused)
        self.assertEqual(app.elapsed, elapsed)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(app.hover_hours())
        self.assertEqual(app.view, "graph")
        self.key(pg.K_ESCAPE)
        self.assertEqual(app.view, "editor")

    def test_chart_clicks_keep_a_reading_until_the_pointer_reenters_the_graph(self):
        self.start_chart()
        app = self.app
        self.click(POINT.center)
        self.assertEqual(app.hover_hours(), app.chart.series[0].runtime_h)
        self.click(POINT.move(3, 1).center)
        self.assertEqual(app.hover_hours(), app.target)
        self.move(PLOT_RECT.center)
        self.assertIsNone(app.read_hour)
        mouse_hour = app.hover_hours()
        self.key(pg.K_RIGHT)
        self.assertAlmostEqual(app.hover_hours(), mouse_hour + app.chart.horizon / 100)
        self.assertLess(app.elapsed, TEST_SECONDS)

    def test_settings_return_waits_only_for_a_covered_aimed_socket(self):
        app = self.app
        start = hole(0, 5, 4)
        for target, covered in ((hole(0, 27, 4), True), (hole(0, 8, 4), False)):
            with self.subTest(covered=covered):
                self.assertEqual(SETTINGS_BAR.collidepoint(self.point(target)), covered)
                self.click(self.point(start))
                self.move(self.point(target))
                self.key(pg.K_w)
                bench = app.bench
                self.assertEqual((bench.pending, bench.cursor.target), (start, target))
                before, depth = deepcopy(app.design()), len(app.edits.past)
                self.key(pg.K_F10)
                self.assertTrue(app.settings_open)
                self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
                self.assertFalse(app.settings_open)
                self.send(pg.KEYDOWN, key=pg.K_KP_ENTER, mod=0)
                if covered:
                    self.assertEqual((app.design(), len(app.edits.past)), (before, depth))
                    self.assertEqual((bench.pending, bench.cursor.target), (start, target))
                    self.draw(.018)
                    self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=0)
                self.assertIn(normalized_wire(start, target), bench.layout.wires)
                self.assertEqual(len(app.edits.past), depth + 1)
                self.key(pg.K_z, pg.KMOD_CTRL)
                self.assertEqual(app.design(), before)

    def test_settings_return_does_not_delete_or_place_under_the_painted_card(self):
        app = self.app
        bench = app.bench
        name = "330 Ω resistor"
        self.assertTrue(bench.place_at(name, None, (0, 24, 2), 0))
        ref = bench.selected
        pose = bench.camera.screen(bench.rect(ref).center)
        self.assertTrue(SETTINGS_BAR.collidepoint(pose))
        self.key(pg.K_F10)
        self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
        depth = len(app.edits.past)
        self.send(pg.KEYDOWN, key=pg.K_BACKSPACE, mod=pg.KMOD_CTRL)
        self.assertIn(ref, app.board)
        self.assertEqual(len(app.edits.past), depth)
        self.draw(.018)
        self.key(pg.K_BACKSPACE, pg.KMOD_CTRL)
        self.assertNotIn(ref, app.board)

        bench.placement.start(bench, name)
        target = bench.camera.screen(bench.part_rect("resistor", (0, 24, 7), 0).center)
        self.move(target)
        self.draw()
        spot = bench.placement.target(bench)
        pose = bench.camera.screen(bench.part_rect("resistor", spot, 0).center)
        self.assertTrue(SETTINGS_BAR.collidepoint(pose))
        self.key(pg.K_F10)
        self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
        self.send(pg.KEYDOWN, key=pg.K_SPACE, mod=0)
        self.assertEqual((bench.armed, len(app.edits.past)), (name, depth + 1))
        self.draw(.018)
        self.key(pg.K_KP_ENTER)
        self.assertEqual((bench.armed, len(app.edits.past)), (None, depth + 2))
        self.assertEqual(bench.layout.positions[bench.selected], spot)

    def test_settings_return_wheel_uses_the_mouse_position_in_the_last_settings_frame(self):
        app = self.app
        bench = app.bench
        inner, outer = self.point(hole(0, 27, 4)), self.point(hole(0, 8, 4))
        self.assertTrue(SETTINGS_BAR.collidepoint(inner))
        self.assertFalse(SETTINGS_BAR.collidepoint(outer))
        for previous, actual in ((outer, inner), (inner, outer)):
            for with_coordinates in (True, False):
                with self.subTest(covered=actual == inner, with_coordinates=with_coordinates):
                    self.click(window.FIT.center)
                    self.move(previous)
                    self.key(pg.K_F10)
                    self.assertTrue(app.settings_open)
                    self.move(previous if with_coordinates else actual)
                    self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
                    zoom = bench.camera.zoom
                    coordinates = {"pos": actual} if with_coordinates else {}
                    self.send(pg.MOUSEWHEEL, x=0, y=1, precise_y=1.0, **coordinates)
                    self.assertEqual(bench.camera.zoom > zoom, actual == outer)
                    self.draw(.018)
                    if actual == inner:
                        self.move(actual)
                        self.send(pg.MOUSEWHEEL, x=0, y=1, precise_y=1.0)
                        self.assertGreater(bench.camera.zoom, zoom)

    def test_controls_do_not_escape_settings_dialogs_or_respond_to_held_commands(self):
        self.start_chart()
        app = self.app
        self.key(pg.K_SPACE)
        for key in (pg.K_s, pg.K_SPACE, pg.K_b, pg.K_TAB, pg.K_PAGEDOWN):
            self.send(pg.KEYDOWN, key=key, mod=0, repeat=True)
            self.key(key, pg.KMOD_CTRL)
        self.key(pg.K_F10)
        self.assertTrue(app.settings_open)
        for key in (pg.K_TAB, pg.K_s, pg.K_b, pg.K_PAGEDOWN):
            self.key(key)
        self.key(pg.K_ESCAPE)
        self.click((643, 193))
        self.assertTrue(app.dialogs.open)
        for key in (pg.K_TAB, pg.K_s, pg.K_SPACE, pg.K_b, pg.K_PAGEDOWN):
            self.key(key)
        self.assertEqual((app.view, app.speed, app.paused, app.read_hour, app.breakdown_page),
                         ("graph", 1, True, None, 0))

    def test_pause_speed_load_pages_and_replay_preserve_the_build(self):
        self.start_chart()
        app = self.app
        design = deepcopy(app.design())
        self.key(pg.K_s)
        self.assertEqual(app.speed, 2)
        self.key(pg.K_SPACE)
        self.key(pg.K_PAGEDOWN)
        self.key(pg.K_PAGEDOWN)
        self.assertEqual(app.breakdown_page, 1)
        self.key(pg.K_PAGEUP)
        self.assertEqual(app.breakdown_page, 0)
        self.key(pg.K_SPACE, dt=TEST_SECONDS / 2)
        self.assertEqual(app.elapsed, TEST_SECONDS)
        self.key(pg.K_END)
        self.key(pg.K_PAGEDOWN)
        self.key(pg.K_SPACE)
        self.assertEqual((app.speed, app.breakdown_page, app.read_hour), (1, 0, None))
        self.assertLess(app.elapsed, TEST_SECONDS)
        self.assertEqual(app.design(), design)

    def test_pack_preview_during_playback_restores_reading_or_starts_a_new_test(self):
        self.start_chart()
        app = self.app
        self.key(pg.K_SPACE)
        self.key(pg.K_TAB)
        saved = app.chart, app.elapsed, app.read_hour, deepcopy(app.design())
        self.key(pg.K_b)
        self.assertEqual(app.pack_key, app.supply.product)
        self.key(pg.K_END)
        self.assertEqual(app.pack_key, "Spektrum 3S Pro")
        self.key(pg.K_RETURN, pg.KMOD_ALT)
        self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=0, repeat=True)
        self.assertEqual(app.view, "batteries")
        self.assertEqual(app.design(), saved[-1])
        self.key(pg.K_ESCAPE)
        self.assertEqual((app.chart, app.elapsed, app.read_hour, app.design()), saved)
        self.assertTrue(app.paused)
        self.key(pg.K_b)
        self.key(pg.K_HOME)
        self.key(pg.K_UP)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(app.view, "graph")
        self.assertIsNone(app.read_hour)
        self.assertFalse(app.paused)
        self.assertEqual(app.supply.product, "Spektrum 3S Pro")
        self.assertEqual(len(app.chart.series), 1)
        self.assertEqual(app.chart.series[0].load_w, saved[0].series[0].load_w)
        self.key(pg.K_TAB)
        self.assertEqual(app.read_hour, app.target)

    def test_out_of_range_target_is_not_a_graph_stop(self):
        self.app.pico_example()
        self.app.target = 100000
        self.draw()
        self.key(pg.K_t)
        app = self.app
        self.assertEqual(len(app.chart.series), 1)
        self.assertEqual(app.chart.landmarks(), [0, app.chart.horizon])
        self.key(pg.K_TAB)
        self.assertEqual(app.read_hour, app.chart.horizon)
        self.key(pg.K_TAB)
        self.assertEqual(app.read_hour, 0)

    def test_battery_guide_follows_keyboard_preview_through_the_comparison(self):
        app = self.app
        self.key(pg.K_g)
        for _ in STEPS:
            app.lesson.skip_step()
        self.key(pg.K_t)
        self.assertEqual((app.view, app.lesson.step), ("batteries", 0))
        self.key(pg.K_RETURN)
        self.assertEqual(app.lesson.step, 1)
        self.key(pg.K_END)
        self.key(pg.K_UP)
        self.assertNotEqual(app.pack_key, app.supply.product)
        self.key(pg.K_RETURN)
        self.assertEqual((app.view, app.lesson.step, app.supply.product), ("graph", 2, "Spektrum 3S"))
        self.key(pg.K_SPACE)
        self.key(pg.K_s)
        self.key(pg.K_RETURN)
        self.assertEqual(app.elapsed, TEST_SECONDS)
        self.key(pg.K_TAB)
        self.assertEqual(app.lesson.read_at, app.chart.series[0].runtime_h)
        self.assertIn("0.000 Wh left", app.lesson.runtime()[2])
        self.key(pg.K_RETURN)
        self.key(pg.K_PAGEDOWN)
        self.key(pg.K_b)
        self.assertEqual((app.view, app.breakdown_page), ("graph", 1))
        self.key(pg.K_RETURN)
        self.assertTrue(app.lesson.comparing)
        self.key(pg.K_RETURN)
        self.assertIsNone(app.lesson)
        self.assertEqual((app.view, app.supply.product, app.breakdown_page), ("graph", "Spektrum 3S", 0))

    def test_pack_cards_and_time_marker_move_then_settle_or_snap_when_reduced(self):
        self.start_chart()
        self.key(pg.K_SPACE)

        def animate(key, box):
            self.send(pg.KEYDOWN, key=key, mod=0)
            hashes = []
            for _ in range(10):
                self.draw(.04)
                hashes.append(hash(pg.image.tobytes(self.screen.subsurface(box), "RGB")))
            self.assertEqual(hashes[-1], hashes[-3])
            self.assertEqual(len(set(hashes)) == 1, still)

        for still in (False, True):
            self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = still
            self.key(pg.K_HOME)
            animate(pg.K_END, PLOT_RECT)
            animate(pg.K_PAGEDOWN, (995, 235, 250, 220))
            self.key(pg.K_PAGEUP)
            self.key(pg.K_b, dt=.5)
            animate(pg.K_END, (32, 176, 271, 511))
            animate(pg.K_HOME, (750, 370, 470, 9))
            self.key(pg.K_ESCAPE, dt=.5)

    def test_find_header_pin_and_start_a_wire_from_a_zoomed_controller(self):
        app = self.app
        app.pico_example()
        b = app.bench
        b.zoom(2.5)
        self.draw()
        initial = deepcopy(app.design())
        self.key(pg.K_p)
        self.assertEqual((app.pin_ref, app.pin_map.key), ("P1", "left0"))
        self.key(pg.K_RIGHT)
        self.key(pg.K_DOWN)
        self.assertEqual(app.pin_map.key, "right1")
        self.key(pg.K_END)
        self.key(pg.K_f)
        end = pin_end("P1", "right19")
        self.assertEqual(b.cursor.target, end)
        self.assertIsNone(b.pending)
        self.assertTrue(b.camera.frame.collidepoint(self.point(b.end_hole(end))))
        self.assertEqual(app.design(), initial)
        self.key(pg.K_p)
        self.assertEqual(app.pin_map.key, "right19")
        self.key(pg.K_TAB)
        self.assertEqual(app.pin_map.key, "left0")
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.key(pg.K_RETURN)
        self.assertEqual((b.cursor.target, b.pending), (end, end))
        self.key(pg.K_DOWN)
        self.key(pg.K_KP_ENTER)
        self.assertIn(normalized_wire(end, b.cursor.target), b.layout.wires)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(app.design(), initial)

    def test_pin_map_turn_shows_the_action_which_the_overlapping_button_will_take(self):
        app = self.app
        app.pico_example()
        self.draw()
        b = app.bench
        start = pin_end("P1", "right2")
        self.click(self.point(b.end_hole(start)))
        self.move(self.point(b.end_hole(pin_end("P1", "left5"))))
        self.key(pg.K_w)
        before = deepcopy(app.design()), b.pending
        self.assertEqual(before[1], start)
        area = window.PINOUT.inflate(-22, -12)
        for button, pin_ref in ((window.PINOUT, "P1"), (PIN_BACK, None)):
            self.move(button.center)
            for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                self.send(kind, pos=button.center, button=1)
            self.draw(.05)
            self.assertEqual(app.pin_ref, pin_ref)
            self.assertEqual(app.transition.area, self.screen.get_rect())
            self.assertEqual(app.transition.outgoing.get_alpha(), 64)
            visible = pg.image.tobytes(self.screen.subsurface(area), "RGB")
            app.draw()
            expected = self.screen.subsurface(area).copy()
            tint = pg.Surface(area.size, depth=32)
            tint.fill("#102a40")
            tint.set_alpha(64)
            expected.blit(tint, (0, 0))
            self.assertEqual(visible, pg.image.tobytes(expected, "RGB"))
            self.assertEqual((app.design(), b.pending), before)
            if pin_ref:
                self.draw(.25)
        self.click(window.PINOUT.center)
        self.assertEqual(app.pin_ref, "P1")
        self.assertEqual((app.design(), b.pending), before)

    def open_strip(self, key="left5"):
        self.key(pg.K_g)
        self.click((1120, 672))
        b = self.app.bench
        b.page_to(0)
        b.select(["P1"])
        b.cursor.aim(b, pin_end("P1", key))
        self.key(pg.K_p)
        self.assertEqual(self.app.pin_map.key, key)
        return b

    def test_controller_strip_skips_plastic_and_finds_exposed_holes_without_wiring(self):
        b = self.open_strip()
        initial = deepcopy(self.app.design())
        pin = pin_end("P1", "left5")
        sockets, spare = shared_strip(b, pin)
        self.assertEqual(spare, hole(0, 6, 8))
        self.assertEqual([z for _, z, _ in sockets], [None, None, pin, spare, hole(0, 6, 9)])
        for i in (0, 1):
            self.click(SOCKETS[i].center)
            self.assertEqual(self.app.pin_ref, "P1")
        self.click((SOCKETS[4].centerx, SOCKETS[4].bottom - 7))
        self.assertEqual(b.cursor.target, hole(0, 6, 9))
        self.assertIsNone(b.pending)
        self.assertEqual(self.app.design(), initial)
        self.key(pg.K_UP)
        self.key(pg.K_UP)
        self.key(pg.K_p)
        self.key(pg.K_s, pg.KMOD_CTRL)
        self.assertEqual(self.app.pin_ref, "P1")
        self.key(pg.K_s)
        self.assertEqual(b.cursor.target, spare)
        self.assertEqual(self.app.design(), initial)

    def test_spare_ignores_wire_ends_and_pending_contact_and_keeps_a_loose_wire(self):
        b = self.open_strip("left18")
        pin = pin_end("P1", "left18")
        near, far = hole(0, 19, 8), hole(0, 19, 9)
        contacts, spare = shared_strip(b, pin)
        self.assertEqual(spare, near)
        self.assertEqual(contacts[2][1:], (pin, 1))
        self.key(pg.K_ESCAPE)
        b.choose_pin(near)
        b.choose_pin(hole(0, 22, 9))
        b.choose_pin(far)
        self.key(pg.K_p)
        self.assertIsNone(shared_strip(b, pin)[1])
        self.assertFalse(any(r == SPARE for r, _ in self.app.canvas.targets))
        self.key(pg.K_s)
        self.assertEqual(self.app.pin_ref, "P1")
        self.assertIn("No free holes", self.app.notice)
        self.key(pg.K_ESCAPE)
        b.choose_pin(far)
        b.choose_pin(hole(0, 4, 0))
        initial = deepcopy(self.app.design())
        self.key(pg.K_p)
        self.click(SPARE.center)
        self.assertEqual((b.cursor.target, b.pending), (far, hole(0, 4, 0)))
        self.assertEqual(self.app.design(), initial)
        self.key(pg.K_RETURN)
        self.assertIn(normalized_wire(far, hole(0, 4, 0)), b.layout.wires)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(self.app.design(), initial)

    def test_strip_highlight_tracks_hover_and_respects_reduced_motion(self):
        self.open_strip()
        for still in (False, True):
            self.app.canvas.reduced_motion = self.app.settings["reduced_motion"] = still
            self.draw(.5)
            for slot in (4, 2, 3):
                self.move(SOCKETS[slot].center)
                images = []
                for _ in range(10):
                    self.draw(.03)
                    images.append(hash(pg.image.tobytes(self.screen.subsurface((1009, 349, 232, 96)), "RGB")))
                self.assertEqual(len(set(images)) == 1, still)
                self.assertEqual(images[-1], images[-3])

    def test_guided_data_leads_remain_separate_selectable_and_clear_of_spares(self):
        b = self.open_strip("left18")
        self.key(pg.K_f)
        self.key(pg.K_ESCAPE)
        b.zoom(2.02)
        b.page_to(0)
        self.draw()
        original = deepcopy(self.app.design())
        tracks = []
        for key, name in (("left18", "SDA"), ("left19", "SCL")):
            pin = pin_end("P1", key)
            wire = normalized_wire(pin, pin_end("P2", name))
            path = b.routes[wire]
            self.assertEqual((path[0], path[-1]), tuple(b.point(b.end_hole(e)) for e in wire))
            spare = shared_strip(b, pin)[1]
            self.assertIsNone(b.wire_at(b.point(spare)))
            for start, stop in pairwise(path[1:-1]):
                self.assertFalse(b.rect("P1").clipline(start, stop))
                self.assertFalse(b.rect("P2").clipline(start, stop))
            a, z = max(pairwise(path), key=lambda pair: abs(pair[0][1] - pair[1][1]))
            mid = (a[0], (a[1] + z[1]) // 2)
            tracks.append(mid[0])
            self.assertEqual(b.wire_at(mid), wire)
            self.click(b.camera.screen(mid))
            self.assertEqual(b.selected_wire, wire)
            self.key(pg.K_DELETE)
            self.assertNotIn(wire, b.routes)
            self.key(pg.K_z, pg.KMOD_CTRL)
            b = self.app.bench
            self.assertEqual(b.routes[wire], path)
            self.assertEqual(self.app.design(), original)
        self.assertGreater(abs(tracks[0] - tracks[1]), 8)

    def test_header_preview_and_connection_use_the_same_path_in_either_direction(self):
        b = self.open_strip("left18")
        self.key(pg.K_f)
        wire = normalized_wire(pin_end("P1", "left18"), pin_end("P2", "SDA"))
        expected = b.routes[wire]
        for start, stop in (wire, wire[::-1]):
            b.remove_wire(wire)
            b.cursor.aim(b, start)
            self.key(pg.K_RETURN)
            b.cursor.aim(b, stop)
            with patch("battery_quest.workbench.bench_view.ghost_lead") as preview:
                self.draw(.1)
            path = expected if start == wire[0] else expected[::-1]
            self.assertEqual(preview.call_args.args[1], [b.camera.local(p) for p in path])
            self.key(pg.K_RETURN, dt=.05)
            self.assertEqual(b.routes[wire], expected)
            self.assertIn(tuple(expected), b.motion.paths)

    def test_pin_map_return_waits_for_the_board_before_routing_a_click(self):
        app = self.app
        app.pico_example()
        self.draw()
        b = app.bench
        start, finish = hole(0, 26, 1), hole(0, 0, 1)
        self.click(self.point(start))
        self.assertEqual(b.pending, start)
        self.key(pg.K_p)
        art = app.board[app.pin_ref].profile.art
        pos = self.point(finish)
        self.assertTrue(pin_boxes(art)["left0"].collidepoint(pos))
        before, depth = deepcopy(app.design()), len(app.edits.past)
        self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
        self.assertIsNone(app.pin_ref)
        self.move(pos)
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.send(kind, pos=pos, button=1)
        self.assertEqual((app.design(), len(app.edits.past), b.pending), (before, depth, start))
        self.draw(.05)
        self.click(pos)
        self.assertIn(normalized_wire(start, finish), b.layout.wires)
        self.assertEqual(len(app.edits.past), depth + 1)
        self.assertIsNone(b.pending)

    def test_pin_map_return_does_not_use_the_hidden_keyboard_aim(self):
        app = self.app
        app.pico_example()
        self.draw()
        b = app.bench
        start, aim = hole(0, 26, 1), pin_end("P1", "left5")
        self.click(self.point(start))
        self.move(self.point(b.end_hole(aim)))
        self.key(pg.K_w)
        self.assertEqual(b.cursor.target, aim)
        self.key(pg.K_p)
        self.key(pg.K_TAB)
        self.assertEqual(app.pin_map.key, "left6")
        before, depth = deepcopy(app.design()), len(app.edits.past)
        self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
        self.assertIsNone(app.pin_ref)
        for key in (pg.K_ESCAPE, pg.K_RETURN, pg.K_KP_ENTER):
            self.send(pg.KEYUP, key=key, mod=0)
            self.send(pg.KEYDOWN, key=key, mod=0)
        self.assertEqual((app.design(), len(app.edits.past), b.pending, b.cursor.target), (before, depth, start, aim))
        self.draw(.05)
        self.key(pg.K_KP_ENTER)
        self.assertIn(normalized_wire(start, aim), b.layout.wires)
        self.assertEqual(len(app.edits.past), depth + 1)

    def test_power_supplies_return_waits_before_using_a_board_contact(self):
        app = self.app
        app.pico_example()
        self.draw()
        b = app.bench
        start, finish = hole(0, 26, 1), hole(0, 0, 2)
        self.click(self.point(start))
        for key in (pg.K_b, pg.K_END, pg.K_RETURN):
            self.key(key)
        self.assertEqual(app.view, "feeds")
        pos = self.point(finish)
        self.assertTrue(supply_controls.LABELS[0].collidepoint(pos))
        before, depth = deepcopy(app.design()), len(app.edits.past)
        self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
        self.assertEqual(app.view, "editor")
        self.move(pos)
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.send(kind, pos=pos, button=1)
        self.assertEqual((app.design(), len(app.edits.past), b.pending), (before, depth, start))
        self.draw(.05)
        self.click(pos)
        self.assertIn(normalized_wire(start, finish), b.layout.wires)
        self.assertEqual(len(app.edits.past), depth + 1)

    def test_board_removal_cancel_waits_before_using_a_covered_contact(self):
        app = self.app
        self.key(pg.K_EQUALS)
        for col in (5, 6):
            self.click(self.point(hole(1, col, 3)))
        start, finish = hole(1, 8, 5), hole(0, 14, 9)
        lead = normalized_wire(start, finish)
        before, depth = deepcopy(app.design()), len(app.edits.past)
        cancel = action_rect("confirm", "cancel")
        for mouse in (False, True):
            with self.subTest(mouse=mouse):
                self.click(self.point(start))
                self.key(pg.K_MINUS)
                self.assertEqual(app.dialogs.panel.title, "Remove Board 2?")
                point = self.point(finish)
                self.assertTrue(cancel.collidepoint(point))

                def press(pos):
                    for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                        self.send(kind, pos=pos, button=1)

                if mouse:
                    press(cancel.center)
                else:
                    self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
                self.assertIsNone(app.dialogs.panel)
                press(point)
                self.assertEqual((app.design(), len(app.edits.past), app.bench.pending), (before, depth, start))
                self.draw(.025)
                self.click(point)
                self.assertIn(lead, app.bench.layout.wires)
                self.assertEqual(len(app.edits.past), depth + 1)
                self.key(pg.K_z, pg.KMOD_CTRL)
                self.assertEqual(app.design(), before)

    def test_board_removal_cancel_waits_before_using_enter_on_hidden_aim(self):
        app = self.app
        self.key(pg.K_EQUALS)
        for col in (5, 6):
            self.click(self.point(hole(1, col, 3)))
        start, aim = hole(1, 8, 5), hole(1, 4, 9)
        self.click(self.point(start))
        self.move(self.point(aim))
        self.key(pg.K_w)
        self.assertEqual(app.bench.cursor.target, aim)
        before, depth = deepcopy(app.design()), len(app.edits.past)
        self.key(pg.K_MINUS)
        self.assertEqual(app.dialogs.panel.focus.role, "cancel")
        self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=0)
        self.assertIsNone(app.dialogs.panel)
        for key in (pg.K_KP_ENTER, pg.K_ESCAPE):
            self.send(pg.KEYDOWN, key=key, mod=0)
            self.assertEqual((app.design(), len(app.edits.past)), (before, depth))
            self.assertEqual((app.bench.pending, app.bench.cursor.target), (start, aim))
        self.draw(.025)
        self.key(pg.K_KP_ENTER)
        self.assertIn(normalized_wire(start, aim), app.bench.layout.wires)
        self.assertEqual(len(app.edits.past), depth + 1)

    def test_confirmed_board_removal_waits_for_the_refitted_sockets_to_be_painted(self):
        app = self.app
        self.key(pg.K_EQUALS)
        for col in (5, 6):
            self.click(self.point(hole(1, col, 3)))
        bench = app.bench
        crop = bench.camera.crop.copy()
        previous = (hole(0, 6, 0), hole(0, 8, 0))
        before, depth = deepcopy(app.design()), len(app.edits.past)
        points = tuple(map(self.point, previous))
        self.assertTrue(all(not SHORT.collidepoint(point) for point in points))
        self.assertEqual(tuple(bench.hit(bench.camera.world(point)) for point in points), previous)
        self.key(pg.K_MINUS)
        self.assertEqual(app.dialogs.panel.title, "Remove Board 2?")
        self.key(pg.K_TAB)
        self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=0)
        self.assertIsNone(app.dialogs.panel)
        self.assertEqual(set(bench.panels), {0})
        wires = bench.layout.wires.copy()
        sockets = tuple(bench.hit(bench.camera.world(point)) for point in points)
        self.assertNotIn(None, sockets)
        self.assertNotEqual(sockets, previous)
        for point in points:
            for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                self.send(kind, pos=point, button=1)
        self.assertEqual((bench.layout.wires, bench.pending, len(app.edits.past)), (wires, None, depth + 1))
        self.draw(.025)
        for point in points:
            self.click(point)
        self.assertEqual(bench.layout.wires, wires | {normalized_wire(*sockets)})
        self.assertEqual(len(app.edits.past), depth + 2)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual((app.design(), app.bench.page, app.bench.camera.crop), (before, 1, crop))

    def test_empty_board_removal_waits_before_starting_on_a_refitted_socket(self):
        app = self.app
        self.key(pg.K_EQUALS)
        bench = app.bench
        self.assertEqual(bench.layout.board_contents(1), (set(), set(), set()))
        old = hole(0, 6, 0)
        point = self.point(old)
        self.assertEqual(bench.hit(bench.camera.world(point)), old)
        depth = len(app.edits.past)
        self.send(pg.KEYDOWN, key=pg.K_MINUS, mod=0)
        self.assertIsNone(app.dialogs.panel)
        self.assertEqual(set(bench.panels), {0})
        new = bench.hit(bench.camera.world(point))
        self.assertIsNotNone(new)
        self.assertNotEqual(new, old)
        for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
            self.send(kind, pos=point, button=1)
        self.assertIsNone(bench.pending)
        self.assertEqual(len(app.edits.past), depth + 1)
        self.draw(.025)
        self.click(point)
        self.assertEqual(bench.pending, new)

    def test_rotated_dip_pin_diagram_and_double_press_match_the_board(self):
        app = self.app
        app.try_xor()
        b = app.bench
        b.layout.turns["P1"] = 2
        b.refresh()
        self.draw()
        self.click(window.PINOUT.center)
        self.key(pg.K_UP)
        self.assertEqual(app.pin_map.key, "VCC")
        self.key(pg.K_RIGHT)
        self.assertEqual(app.pin_map.key, "4B")
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertEqual(app.pin_map.key, "4A")
        before = b.layout.wires.copy()
        point = pin_boxes("74hc86")["1Y"].center
        for _ in range(2):
            self.move(point)
            self.send(pg.MOUSEBUTTONDOWN, pos=point, button=1)
            self.send(pg.MOUSEBUTTONUP, pos=point, button=1)
            self.draw(.03)
        self.assertIsNone(app.pin_ref)
        self.assertEqual(b.pending, pin_end("P1", "1Y"))
        self.assertEqual(b.layout.wires, before)
        self.assertEqual(b.hit(b.camera.world(self.point(b.end_hole(b.pending)))), b.pending)
        self.assertFalse(b.box_start or b.drag or b.click_contact)

    def test_pin_map_starts_from_aim_and_can_reselect_a_wire_without_adding_it(self):
        app = self.app
        app.try_xor()
        b = app.bench
        b.select([])
        pin = pin_end("P1", "1Y")
        lead = normalized_wire(pin, pin_end("P2", "1"))
        b.choose_pin(pin_end("P2", "1"))
        self.move(self.point(b.end_hole(pin)))
        self.key(pg.K_w)
        self.assertEqual(b.cursor.target, pin)
        self.key(pg.K_p)
        self.assertEqual(app.pin_map.key, "1Y")
        self.key(pg.K_RETURN, pg.KMOD_SHIFT)
        self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=0, repeat=True)
        self.assertEqual(app.pin_ref, "P1")
        before = b.layout.wires.copy()
        self.key(pg.K_RETURN)
        self.assertIsNone(b.pending or b.cursor.target)
        self.assertEqual(b.selected_wire, lead)
        self.assertEqual(before, b.layout.wires)

    def test_power_supplies_wave_keeps_the_visible_action_live_in_both_directions(self):
        app = self.app
        app.pico_example()
        self.draw()
        b = app.bench
        start, finish = hole(0, 26, 1), hole(0, 0, 2)
        self.click(self.point(start))
        self.assertEqual(b.pending, start)
        before = deepcopy(app.design())
        area = pg.Rect(105, 278, 72, 14)

        def match_live_pixels():
            self.assertIsNone(app.transition.area)
            self.assertEqual(app.transition.outgoing.get_alpha(), 64)
            visible = pg.image.tobytes(self.screen.subsurface(area), "RGB")
            app.draw()
            expected = self.screen.subsurface(area).copy()
            tint = pg.Surface(area.size, depth=32)
            tint.fill("#102a40")
            tint.set_alpha(64)
            expected.blit(tint, (0, 0))
            self.assertEqual(visible, pg.image.tobytes(expected, "RGB"))

        self.key(pg.K_b)
        self.key(pg.K_END)
        self.key(pg.K_RETURN, dt=.043)
        self.assertEqual(app.view, "feeds")
        match_live_pixels()
        self.click(RAIL_LABELS[1].center)
        self.assertTrue(app.lower_rails)
        self.assertEqual((app.design(), b.pending), (before, start))

        self.key(pg.K_ESCAPE, dt=.043)
        self.assertEqual(app.view, "editor")
        match_live_pixels()
        self.click(self.point(finish))
        self.assertIn(normalized_wire(start, finish), b.layout.wires)
        self.assertIsNone(b.pending)

    def test_power_menu_does_not_leak_keys_to_docked_or_large_board(self):
        app, b, p = self.app, self.app.bench, self.app.planner
        start = hole(0, 4, 2)
        self.click(self.point(start))
        for docked in (False, True):
            if p.panels != docked:
                self.key(pg.K_F2)
            self.key(pg.K_b)
            self.key(pg.K_DELETE)
            self.key(pg.K_TAB, pg.KMOD_SHIFT)
            self.assertEqual((p.drawer, p.power_index), ("pack", 2))
            self.key(pg.K_UP)
            self.assertEqual(p.power_index, 1)
            self.send(pg.KEYDOWN, key=pg.K_SPACE, mod=0, repeat=True)
            self.assertEqual(app.view, "editor")
            self.key(pg.K_RETURN)
            self.assertEqual(app.view, "batteries")
            self.key(pg.K_ESCAPE)
            self.assertEqual((p.drawer, b.pending), (None, start))
            self.assertEqual(b.layout.wires, Feed().leads("S1"))
        self.key(pg.K_f, pg.KMOD_CTRL)
        self.key(pg.K_b)
        self.assertTrue(app.search.is_focused)
        self.assertIsNone(p.drawer)

    def test_power_drawer_clicks_follow_the_unfolding_menu(self):
        app, b, p = self.app, self.app.bench, self.app.planner
        start = hole(0, 4, 2)
        self.click(self.point(start))
        wires = b.layout.wires.copy()
        for docked in (False, True):
            if docked:
                self.key(pg.K_F2, dt=.4)
            for steady in (True, False):
                with self.subTest(docked=docked, reduced_motion=steady):
                    app.canvas.reduced_motion = app.settings["reduced_motion"] = steady
                    self.key(pg.K_b, dt=.018)
                    target = p.power_button(2)
                    self.move(target.center)
                    self.assertEqual(p.power_index, 2 if steady else 0)
                    self.click(target.center)
                    if not steady:
                        self.assertEqual((app.view, p.drawer), ("editor", "pack"))
                        self.click(target.center)
                    self.assertEqual((app.view, p.drawer), ("feeds", None))
                    self.assertEqual((b.pending, b.layout.wires), (start, wires))
                    self.key(pg.K_ESCAPE)

        app.canvas.reduced_motion = app.settings["reduced_motion"] = False
        self.key(pg.K_b, dt=.04)
        target = p.power_button(2)
        self.click((target.centerx, target.top + 5))
        self.assertEqual((app.view, b.pending, b.layout.wires), ("feeds", start, wires))
        self.key(pg.K_ESCAPE)
        for k in (pg.K_b, pg.K_END, pg.K_RETURN):
            self.send(pg.KEYDOWN, key=k, mod=0)
        self.assertEqual((app.view, b.pending, b.layout.wires), ("feeds", start, wires))

    def test_wire_drawer_ignores_hidden_swatches_but_keeps_shortcuts_live(self):
        app, b, p = self.app, self.app.bench, self.app.planner
        start = hole(0, 8, 1)
        self.click(self.point(start))
        wire_set = b.layout.wires.copy()
        self.key(pg.K_c, dt=.01)
        pos = p.picker.keys[2].center
        self.move(pos)
        self.assertIsNone(p.picker.focus)
        self.click(pos)
        self.assertEqual((p.drawer, b.ink, b.pending), ("wire", "Auto", start))
        self.click(pos)
        self.assertEqual((p.drawer, b.ink, b.pending), (None, "Orange", start))
        for k in (pg.K_c, pg.K_KP0):
            self.send(pg.KEYDOWN, key=k, mod=0)
        self.assertEqual((p.drawer, b.ink, b.pending, b.layout.wires), (None, "Auto", start, wire_set))

    def test_rail_preview_does_not_pan_until_find_and_keeps_a_loose_jumper(self):
        app, b = self.app, self.app.bench
        b.add_board()
        b.zoom(2)
        self.draw()
        b.choose_pin(hole(1, 3, 2))
        original = b.camera.crop.copy(), b.pending, deepcopy(app.design())
        for key in (pg.K_b, pg.K_END, pg.K_RETURN, pg.K_LEFT, pg.K_DOWN):
            self.key(key)
        self.assertEqual((app.view, app.power_panel.page, app.lower_rails), ("feeds", 0, True))
        self.assertEqual((b.camera.crop, b.pending, app.design()), original)
        self.assertEqual(b.page, 1)
        self.key(pg.K_f)
        self.assertEqual((app.view, b.page, b.cursor.target), ("editor", 0, hole(0, 28, LOWER_PLUS)))
        self.assertTrue(b.camera.frame.collidepoint(self.point(b.cursor.target)))
        self.assertEqual((b.pending, app.design()), original[1:])

    def test_rail_choice_keyboard_shares_click_actions_without_duplicate_history(self):
        app = self.app
        for key in (pg.K_b, pg.K_UP, pg.K_KP_ENTER, pg.K_DOWN, pg.K_TAB, pg.K_TAB, pg.K_TAB):
            self.key(key)
        self.assertEqual(app.power_panel.focus, FIND)
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertTrue(app.power_panel.focus.collidepoint((878, 578)))
        old = deepcopy(app.design())
        self.send(pg.KEYDOWN, key=pg.K_SPACE, mod=0, repeat=True)
        self.assertEqual(app.design(), old)
        self.key(pg.K_SPACE)
        self.assertEqual(app.rail_output()[0], "S2")
        self.assertTrue(app.rail_output()[1].leads("S2") <= app.board.wiring.wires)
        self.assertIsNone(app.power_panel.focus)
        self.click((1019, 540))
        self.assertEqual(app.rail_output()[1].voltage, 3.3)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertIsNone(app.board.wiring.feeds["S2"].voltage)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(app.design(), old)

    def test_gate_traces_require_a_real_drive_and_do_not_animate_missing_outputs(self):
        app = self.app
        app.try_xor()
        b = app.bench

        def channel():
            return signals(b.nets, "P1", "1Y", ("1A", "1B"))

        self.assertEqual(channel(), {"1A": "HIGH", "1B": "LOW", "1Y": "HIGH"})
        b.remove_wire(normalized_wire(pin_end("P1", "1A"), hole(0, 4, TOP_PLUS)))
        self.assertEqual(channel(), {"1A": "?", "1B": "LOW", "1Y": "?"})
        self.draw()
        self.key(pg.K_p)
        frozen, driven = set(), set()
        for _ in range(40):
            self.draw(.04)
            for box, frames in (((474, 409, 125, 18), frozen), ((206, 424, 130, 17), driven)):
                frames.add(hash(pg.image.tobytes(self.screen.subsurface(box), "RGB")))
        self.assertEqual(len(frozen), 1)
        self.assertGreater(len(driven), 3)
        self.key(pg.K_ESCAPE)
        b.choose_pin(pin_end("P1", "1Y"))
        b.choose_pin(hole(0, 4, TOP_PLUS))
        self.assertEqual(channel()["1Y"], "?")
        b.remove_wire(normalized_wire(pin_end("P1", "VCC"), hole(0, 9, TOP_PLUS)))
        self.assertEqual(set(channel().values()), {"OFF"})

    def test_chip_and_power_views_animate_and_respect_reduced_motion(self):
        app = self.app
        app.try_xor()
        self.draw()

        def sample(rect):
            frames = set()
            for _ in range(10):
                self.draw(.035)
                frames.add(hash(pg.image.tobytes(self.screen.subsurface(rect), "RGB")))
            self.assertEqual(len(frames) == 1, still)

        for still in (False, True):
            app.canvas.reduced_motion = app.settings["reduced_motion"] = still
            self.draw(.5)
            r = app.bench.rect("P1")
            camera = app.bench.camera
            sample(pg.Rect(camera.screen(r.topleft), (180, 100)))
            self.key(pg.K_p)
            sample((53, 350, 700, 136))
            self.key(pg.K_ESCAPE)
            self.key(pg.K_b, dt=.01)
            sample(window.PACK)
            self.key(pg.K_END)
            self.key(pg.K_RETURN, dt=.5)
            self.key(pg.K_DOWN, dt=.01)
            sample((24, 207, 705, 472))
            self.key(pg.K_ESCAPE, dt=.5)

    def test_hidden_catalog_does_not_scroll_or_intercept_pins(self):
        app, b = self.app, self.app.bench
        self.assertEqual(b.camera.frame, window.LARGE)
        self.assertFalse(app.search.visible)
        for h in (hole(0, 0, 1), hole(0, 29, 9)):
            p = self.point(h)
            self.click(p)
            self.assertEqual(b.pending, h)
            self.click(p)
            self.assertIsNone(b.pending)
            self.assertIn("cancelled", app.notice)
        p = self.point(hole(0, 1, 3))
        self.move(p)
        self.send(pg.MOUSEWHEEL, x=0, y=-1)
        self.draw()
        self.assertEqual(b.camera.zoom, .8)
        self.assertEqual(app.library_page, 0)
        # A fractional projection can round one pixel either side of the center.
        self.assertEqual(b.hit(b.camera.world(p)), hole(0, 1, 3))
        self.assertLessEqual(max(abs(x - y) for x, y in zip(self.point(hole(0, 1, 3)), p)), 1)

    def test_reversal_preserves_wire_zoom_and_anchor(self):
        b = self.app.bench
        self.click((435, 718))
        h = hole(0, 8, 3)
        self.click(self.point(h))
        crop = b.camera.crop.copy()
        self.key(pg.K_F2, dt=.05)
        self.assertTrue(SHELL.w < b.camera.frame.w < window.LARGE.w)
        self.key(pg.K_F2, dt=.04)
        self.draw()
        self.assertEqual(b.camera.crop, crop)
        self.assertEqual(b.pending, h)
        self.click(window.WIRE.center)
        self.click(self.point(hole(0, 12, 4)))
        self.assertIsNone(self.app.planner.drawer)
        self.assertEqual(b.pending, h)
        self.click(window.BATTERY.center)
        self.key(pg.K_ESCAPE)
        self.assertEqual(b.pending, h)
        self.click(self.point(hole(0, 12, 4)))
        self.assertIsNone(b.pending)
        self.assertTrue(b.motion.paths)

    def test_color_selection_remove_and_history(self):
        app = self.app
        a, z = hole(0, 2, 0), hole(0, 26, 7)
        wire = normalized_wire(a, z)
        self.click(window.WIRE.center)
        self.click((569, 108))
        self.click(self.point(a))
        self.click(self.point(z))
        b = app.bench
        self.assertEqual(b.layout.colors[wire], "Red")
        path = b.routes[wire]
        mid = b.camera.screen(((path[2][0] + path[3][0]) // 2, path[2][1]))
        self.click(mid)
        self.assertEqual(b.selected_wire, wire)
        self.click(window.WIRE.center)
        self.click((707, 108))
        self.assertEqual(b.layout.colors[wire], "Blue")
        self.assertIn(tuple(path), b.motion.paths)
        self.click((1024, 718))
        self.assertNotIn(wire, b.layout.wires)
        self.assertTrue(any(lift for _, _, lift in b.motion.frames))
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(app.bench.layout.colors[wire], "Blue")
        self.assertEqual(app.bench.ink, "Red")
        self.click((754, 718))
        self.assertNotIn(wire, app.bench.layout.wires)

    def test_color_shortcuts_and_repeated_click_preserve_the_pending_contact(self):
        b, p = self.app.bench, self.app.planner
        original = b.layout.wires.copy()
        self.click(self.point(hole(0, 8, 1)))
        start = b.pending
        self.key(pg.K_c)
        self.move(p.picker.keys[2].center)
        self.key(pg.K_RIGHT)
        self.assertEqual((p.picker.focus, b.ink), (3, "Auto"))
        self.key(pg.K_ESCAPE)
        self.assertEqual((p.drawer, b.pending, b.ink), (None, start, "Auto"))
        self.key(pg.K_c)
        self.key(pg.K_LEFT)
        self.key(pg.K_RETURN)
        self.assertEqual((b.pending, b.ink), (start, "Black"))
        self.key(pg.K_c)
        self.key(pg.K_KP0)
        self.assertEqual(b.ink, "Auto")
        self.key(pg.K_c)
        pos = p.picker.keys[7].center
        for _ in range(2):
            self.send(pg.MOUSEBUTTONDOWN, pos=pos, button=1)
            self.send(pg.MOUSEBUTTONUP, pos=pos, button=1)
            self.draw(.03)
        self.assertEqual((p.drawer, b.ink, b.pending), (None, "Pink", start))
        self.assertEqual(b.layout.wires, original)
        self.key(pg.K_F2)
        self.key(pg.K_c)
        self.assertIsNone(p.drawer)
        self.assertEqual(b.pending, start)

    def test_cancel_then_undo_redo_press_the_visible_control_in_each_layout(self):
        app = self.app
        a, z = hole(0, 2, 0), hole(0, 26, 7)
        self.click(self.point(a))
        self.click(self.point(z))
        wire = normalized_wire(a, z)
        for docked in (False, True):
            if docked:
                self.key(pg.K_F2)
            undo, redo = (pg.Rect(179, 652, 43, 38), pg.Rect(228, 652, 43, 38)) if docked else window.HISTORY
            self.click(self.point(hole(0, 4, 7)))
            self.assertIsNotNone(app.bench.pending)
            self.key(pg.K_z, pg.KMOD_CTRL, .03)
            self.assertIsNone(app.bench.pending)
            self.assertIn(wire, app.bench.layout.wires)
            self.assertTrue(undo.collidepoint(app.canvas.press_point))
            for _ in range(3):
                self.key(pg.K_z, pg.KMOD_CTRL, .035)
                self.assertNotIn(wire, app.bench.layout.wires)
                self.assertTrue(undo.collidepoint(app.canvas.press_point))
                self.key(pg.K_z, pg.KMOD_CTRL | pg.KMOD_SHIFT, .035)
                self.assertTrue(redo.collidepoint(app.canvas.press_point))
                self.assertIn(wire, app.bench.layout.wires)
                self.assertTrue(app.bench.motion.paths)
            self.draw()
            self.assertIsNone(app.canvas.press_point)

    def test_delete_toolbar_explains_empty_selection_and_recovers_when_a_part_is_selected(self):
        app = self.app
        app.pico_example()
        self.draw()
        self.key(pg.K_F2)
        b = app.bench
        b.select([])
        app.planner.library.index = None
        delete = window.ui.edit_rect(2)
        self.move(delete.center)
        self.draw()
        before, depth = deepcopy(app.design()), len(app.edits.past)
        self.click(delete.center)
        self.assertEqual((app.design(), len(app.edits.past)), (before, depth))
        self.assertEqual(app.notice, "Select a part or wire to delete.")
        with patch.object(app.canvas, "button", wraps=app.canvas.button) as buttons:
            with patch.object(app.canvas, "text", wraps=app.canvas.text) as captions:
                self.key(pg.K_DELETE, dt=.035)
        control, = [call for call in buttons.call_args_list if call.args[0] == delete]
        self.assertTrue(control.kwargs["muted"])
        cue, = [call for call in captions.call_args_list if call.args[0] == "Select a part or wire"]
        self.assertLess(cue.args[2], delete.top)
        self.assertTrue(delete.collidepoint(app.canvas.press_point))
        self.assertEqual((app.design(), len(app.edits.past)), (before, depth))
        self.click(b.camera.screen(b.rect("P2").center))
        with patch.object(app.canvas, "button", wraps=app.canvas.button) as buttons:
            self.draw()
        control, = [call for call in buttons.call_args_list if call.args[0] == delete]
        self.assertFalse(control.kwargs["muted"])
        self.key(pg.K_DELETE, dt=.035)
        self.assertNotIn("P2", app.board)
        self.assertEqual(len(app.edits.past), depth + 1)

    def test_search_and_retry_occupied_part_then_drag_to_second_board(self):
        app, b = self.app, self.app.bench
        self.key(pg.K_f, pg.KMOD_CTRL)
        self.assertTrue(app.search.visible and app.search.is_focused)
        self.send(pg.TEXTINPUT, text="Pico")
        self.draw()
        self.assertEqual(app.search.get_text(), "Pico")
        self.key(pg.K_RETURN)
        self.click((125, 266))
        self.assertTrue(b.armed)
        self.assertEqual(b.camera.frame, window.LARGE)
        self.click((482, 369))
        self.assertEqual(len(app.board), 1)
        self.click(window.PARTS.center)
        self.click((125, 266))
        self.click((482, 369))
        self.assertTrue(b.armed)
        self.assertIn("occupied", app.notice)
        self.assertTrue(any(lift for _, _, lift in b.motion.frames))
        self.key(pg.K_ESCAPE)
        self.click((196, 716))
        self.assertEqual(b.page, 1)
        self.key(pg.K_F2)
        self.send(pg.MOUSEBUTTONDOWN, pos=(125, 266), button=1)
        pos = b.camera.screen(b.panels[1].center)
        self.move(pos)
        self.send(pg.MOUSEBUTTONUP, pos=pos, button=1)
        self.draw()
        self.assertEqual(b.layout.positions["P2"][0], 1)
        self.click(window.EXPAND.center)
        self.assertEqual(b.camera.frame, window.LARGE)

    def test_card_browser_keyboard_shortcuts_placement_history_and_rotation(self):
        a, b = self.app, self.app.bench
        initial = deepcopy(a.design())
        self.key(pg.K_F2)
        self.key(pg.K_DOWN)
        self.assertEqual(a.planner.library.index, 1)
        self.key(pg.K_PAGEDOWN)
        self.assertEqual((a.library_page, a.planner.library.index), (1, 7))
        self.key(pg.K_END)
        self.assertEqual(a.planner.library.index, len(a.catalog) - 1)
        self.key(pg.K_RIGHT)
        self.assertEqual((a.category, a.library_page, a.planner.library.index), ("Boards", 0, 0))
        self.key(pg.K_RETURN)
        self.assertEqual(b.armed, "Raspberry Pi Pico")
        self.assertFalse(a.planner.panels)
        self.key(pg.K_r)
        self.assertEqual(b.placement.turns, 2)
        previous = b.placement.spot
        self.key(pg.K_TAB)
        self.assertNotEqual(previous, b.placement.spot)
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertEqual(b.placement.spot, previous)
        self.key(pg.K_LEFT)
        self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=0, repeat=True)
        self.send(pg.KEYDOWN, key=pg.K_r, mod=0, repeat=True)
        self.assertEqual(a.design(), initial)
        anchor = b.placement.spot
        self.key(pg.K_RETURN)
        self.assertEqual((b.layout.positions["P1"], b.layout.turns["P1"]), (anchor, 2))
        self.assertEqual(len(a.edits.past), 1)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(a.design(), initial)
        self.key(pg.K_y, pg.KMOD_CTRL)
        self.assertEqual(a.bench.layout.turns["P1"], 2)

    def test_search_result_takes_priority_over_a_wire_cursor_and_preserves_history(self):
        a = self.app
        a.pico_example()
        self.draw()
        b = a.bench
        initial = deepcopy(a.design())
        self.key(pg.K_w)
        self.assertTrue(b.cursor.target)
        self.key(pg.K_f, pg.KMOD_CTRL)
        self.send(pg.TEXTINPUT, text="330")
        self.draw()
        self.key(pg.K_RETURN)
        self.key(pg.K_DELETE)
        self.key(pg.K_x, pg.KMOD_CTRL)
        self.assertIsNone(b.pending)
        self.assertEqual(a.design(), initial)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(b.armed, "330 Ω resistor")
        self.assertIsNone(b.cursor.target)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertFalse(b.armed)
        self.assertEqual(a.design(), initial)
        self.key(pg.K_F2)
        self.key(pg.K_ESCAPE)
        self.assertFalse(a.planner.panels)

    def test_failed_drop_free_spot_and_place_button_never_fall_through_to_test(self):
        a = self.app
        a.pico_example()
        b = a.bench
        self.draw()
        initial = deepcopy(a.design())
        self.click(window.PARTS.center)
        self.click((120, 265))
        self.click(b.camera.screen(b.rect("P1").center))
        self.assertTrue(b.armed)
        self.assertIn("occupied", a.notice)
        self.assertEqual(a.design(), initial)
        self.click(window.PLACE_SEEK.center)
        self.assertIn("No other free", a.notice)
        self.click(window.PLACE_CANCEL.center)
        self.assertFalse(b.armed)
        self.key(pg.K_F2)
        self.key(pg.K_HOME)
        for _ in range(4):
            self.key(pg.K_DOWN)
        self.key(pg.K_RETURN)
        self.assertIn("Kingbright", b.armed)
        self.move(b.camera.screen(b.rect("P1").center))
        self.click(window.PLACE_TURN.center)
        self.click(window.PLACE_SEEK.center)
        spot = b.placement.spot
        self.assertTrue(b.placement.ready(b, spot))
        for _ in range(2):
            self.send(pg.MOUSEBUTTONDOWN, pos=window.TEST.center, button=1)
            self.send(pg.MOUSEBUTTONUP, pos=window.TEST.center, button=1)
            self.draw(.02)
        self.assertEqual(b.layout.positions["P3"], spot)
        self.assertEqual(b.layout.turns["P3"], 1)
        self.assertEqual(a.view, "editor")
        self.assertFalse(a.error)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(a.design(), initial)

    def test_move_menu_avoids_the_part_and_keeps_its_jumper_ends_through_undo(self):
        a = self.app
        a.pico_example()
        b = a.bench
        self.draw()
        initial = deepcopy(a.design())
        leads = set(b.layout.wires)
        self.click(window.EDIT.center)
        menu = a.edits.actions
        self.assertGreater(menu.rect.left, b.camera.screen(b.rect("P1").bottomright)[0])
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertEqual(a.edits.menu[1][menu.index][0], "Delete")
        self.key(pg.K_RETURN, pg.KMOD_CTRL)
        self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=0, repeat=True)
        self.assertTrue(a.edits.menu)
        self.assertEqual(a.design(), initial)
        self.click(self.point(hole(0, 1, 0)))
        self.assertFalse(a.edits.menu or b.pending or b.armed)
        self.key(pg.K_e)
        self.key(pg.K_RETURN)
        self.key(pg.K_RIGHT)
        self.assertEqual(b.placement.ref, "P1")
        spot = b.placement.spot
        self.assertNotEqual(spot, b.layout.positions["P1"])
        self.assertEqual(a.design(), initial)
        self.key(pg.K_RETURN)
        self.assertEqual(b.layout.positions["P1"], spot)
        self.assertEqual(b.layout.wires, leads)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(a.design(), initial)

    def test_return_picks_the_hovered_card_and_docked_cancel_protects_selection(self):
        a, b = self.app, self.app.bench
        self.key(pg.K_F2)
        self.move(window.ui.card_rect(1).center)
        self.draw()
        self.key(pg.K_RETURN)
        self.assertEqual(b.armed, "Arduino Nano Classic")
        self.key(pg.K_RETURN)
        before = deepcopy(a.design())
        self.key(pg.K_m)
        self.key(pg.K_RIGHT)
        self.key(pg.K_F2)
        self.key(pg.K_DELETE)
        self.assertEqual(b.placement.ref, "P1")
        self.click((110, 672))
        self.assertFalse(b.armed)
        self.assertEqual(a.design(), before)
        self.assertEqual(b.selected, "P1")

    def test_move_between_boards_tracks_preview_and_esc_restores_zoom_and_selection(self):
        a = self.app
        a.pico_example()
        b = a.bench
        b.add_board()
        b.page_to(0)
        b.select(["P1"])
        b.zoom(2.3)
        self.draw()
        before, crop = deepcopy(a.design()), b.camera.crop.copy()
        self.key(pg.K_m)
        self.key(pg.K_PAGEDOWN)
        self.assertEqual((b.page, b.placement.spot[0]), (1, 1))
        self.click((26, 717))
        self.assertEqual((b.page, b.placement.spot[0]), (0, 0))
        self.click((132, 717))
        self.assertEqual((b.page, b.placement.spot[0]), (1, 1))
        self.key(pg.K_ESCAPE)
        self.assertEqual((b.camera.crop, b.page, b.selected), (crop, 0, "P1"))
        self.assertEqual(a.design(), before)
        self.key(pg.K_TAB)
        self.assertEqual(b.selected, "P2")
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertEqual(b.selected, "P1")

    def test_library_part_preview_and_menu_animate_or_settle_immediately(self):
        a = self.app

        def frames(key, area):
            self.send(pg.KEYDOWN, key=key, mod=0)
            hashes = []
            for _ in range(12):
                self.draw(.025)
                hashes.append(hash(pg.image.tobytes(self.screen.subsurface(area), "RGB")))
            self.assertEqual(len(set(hashes)) == 1, a.canvas.reduced_motion)
            self.assertEqual(hashes[-2], hashes[-1])

        for still in (False, True):
            a.canvas.reduced_motion = a.settings["reduced_motion"] = still
            self.key(pg.K_F2)
            self.key(pg.K_HOME)
            self.draw()
            frames(pg.K_DOWN, window.ui.CATALOG_RECT)
            self.key(pg.K_RETURN)
            self.draw()
            frames(pg.K_RIGHT, window.LARGE)
            self.key(pg.K_RETURN)
            self.key(pg.K_e)
            self.draw()
            frames(pg.K_DOWN, a.edits.actions.rect)
            self.key(pg.K_ESCAPE)
            self.key(pg.K_z, pg.KMOD_CTRL)
            self.assertFalse(a.board)

    def branch_parts(self):
        a, b = self.app, self.app.bench
        for x, name in ((3, "Kingbright WP7113ID"), (14, "Green LED · WP7113GD"), (23, "330 Ω resistor")):
            b.layout.positions[a.place_part(name)] = (0, x, 2)
        for row, pin in ((TOP_PLUS, "A"), (TOP_MINUS, "K")):
            b.layout.wires.add(normalized_wire(hole(0, 3, row), pin_end("P1", pin)))
        b.select(["P1"])
        b.refresh()
        self.draw()
        return b

    def test_copy_group_keeps_its_colored_lead_and_held_paste_never_duplicates(self):
        app = self.app
        app.pico_example()
        app.bench.select(["P1", "P2"])
        lead = normalized_wire(pin_end("P1", "left19"), pin_end("P2", "A"))
        app.board.wiring.paint(lead, "Violet")
        original = deepcopy(app.design())
        before = len(app.edits.past)
        self.draw()
        self.key(pg.K_c, pg.KMOD_CTRL, .04)
        self.assertEqual(app.bench.motion.copied, ("P1", "P2"))
        self.assertEqual(app.design(), original)
        self.key(pg.K_v, pg.KMOD_CTRL)
        duplicate = normalized_wire(pin_end("P3", "left19"), pin_end("P4", "A"))
        self.assertEqual(app.board.wiring.colors[duplicate], "Violet")
        self.assertEqual(app.bench.refs(), {"P3", "P4"})
        self.assertFalse(app.bench.motion.copied)
        pasted = deepcopy(app.design())
        for key in (pg.K_v, pg.K_x, pg.K_c):
            self.send(pg.KEYDOWN, key=key, mod=pg.KMOD_CTRL, repeat=True)
        self.assertEqual(app.design(), pasted)
        self.assertEqual(len(app.edits.past), before + 1)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(app.design(), original)
        self.key(pg.K_y, pg.KMOD_CTRL)
        self.assertEqual(app.design(), pasted)

    def test_copy_is_still_in_reduced_motion_and_clipboard_respects_a_pending_lead(self):
        app = self.app
        app.canvas.reduced_motion = app.settings["reduced_motion"] = True
        self.branch_parts()
        self.key(pg.K_c, pg.KMOD_CTRL, .04)
        self.assertFalse(app.bench.motion.copied)
        self.assertIn("Copied 1 part", app.notice)
        app.bench.pending = hole(0, 10, 2)
        initial = deepcopy(app.design())
        for key in (pg.K_v, pg.K_x):
            self.key(key, pg.KMOD_CTRL)
            self.assertEqual(app.design(), initial)
            self.assertEqual(app.bench.pending, hole(0, 10, 2))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_v, pg.KMOD_CTRL)
        self.assertEqual(app.board["P4"].label, app.board["P1"].label)

    def test_copy_clears_the_badge_and_empty_actions_offer_help(self):
        app = self.app
        self.key(pg.K_v, pg.KMOD_CTRL)
        self.assertIn("Ctrl+C", app.notice)
        self.key(pg.K_c, pg.KMOD_CTRL)
        self.assertIn("Tab", app.notice)
        self.branch_parts()
        self.key(pg.K_c, pg.KMOD_CTRL, .05)
        self.assertEqual(app.bench.motion.copied, ("P1",))
        self.draw(.6)
        self.assertFalse(app.bench.motion.copied)

    def preview_series(self):
        self.key(pg.K_e)
        menu = self.app.edits.menu
        index = next(i for i, (label, _) in enumerate(menu[1]) if label.startswith("Wire in series"))
        for _ in range(index):
            self.key(pg.K_DOWN, dt=.04)
        self.key(pg.K_RETURN)
        return self.app.edits.join_mode

    def test_actions_hide_the_last_socket_tooltip_until_the_mouse_returns(self):
        b = self.branch_parts()
        pin = self.point(b.end_hole(pin_end("P1", "K")))
        self.move(pin)
        self.draw()
        self.assertTrue(b.contact_label)
        self.key(pg.K_e)
        self.assertTrue(self.app.edits.menu)
        self.assertFalse(b.hover_end or b.contact_label)
        self.key(pg.K_ESCAPE)
        self.move(pin)
        self.draw()
        self.assertTrue(b.contact_label)
        self.key(pg.K_TAB)
        self.assertEqual(b.selected, "P2")
        self.assertFalse(b.hover_end or b.contact_label)

    def test_branch_preview_cancel_protects_wiring_and_restores_camera(self):
        a = self.app
        b = self.branch_parts()
        b.zoom(2.5, b.camera.screen(b.rect("P1").center))
        before, crop, zoom = deepcopy(a.design()), b.camera.crop.copy(), b.camera.zoom
        pair = self.preview_series()
        self.assertEqual((pair.source, pair.target, pair.mode), ("P1", "P2", "series"))
        self.assertTrue(b.camera.crop.contains(b.rect("P2")))
        self.assertEqual(len(pair.added), 2)
        self.assertEqual(pair.removed, [normalized_wire(hole(0, 3, TOP_MINUS), pin_end("P1", "K"))])
        self.key(pg.K_TAB)
        self.assertEqual(pair.target, "P3")
        self.move(b.camera.screen(b.rect("P2").center))
        self.assertEqual(pair.target, "P3")
        self.key(pg.K_h)
        self.assertEqual(pair.target, "P2")
        self.key(pg.K_DOWN)
        self.assertEqual((pair.mode, pair.removed), ("parallel", []))
        for key in (pg.K_DELETE, pg.K_F2, pg.K_t, pg.K_w, pg.K_p):
            self.key(key)
        self.key(pg.K_x, pg.KMOD_CTRL)
        self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=0, repeat=True)
        self.assertIs(a.edits.join_mode, pair)
        self.assertEqual(a.design(), before)
        self.key(pg.K_ESCAPE)
        self.assertIsNone(a.edits.join_mode)
        self.assertEqual(a.design(), before)
        self.assertEqual((b.camera.crop, b.camera.zoom, b.selected), (crop, zoom, "P1"))
        self.assertFalse(a.edits.past)

    def test_next_locks_a_branch_across_a_third_part_until_connect_or_follow(self):
        a = self.app
        b = self.branch_parts()
        wire = normalized_wire(hole(0, 3, TOP_MINUS), pin_end("P1", "K"))
        b.layout.paint(wire, "Violet")
        before = deepcopy(a.design())
        pair = self.preview_series()
        self.move(b.camera.screen(b.rect("P3").center))
        self.assertEqual(pair.target, "P3")
        self.click(join_preview.HOLD.center)
        self.move(b.camera.screen(b.rect("P2").center))
        self.assertEqual(pair.target, "P3")
        self.key(pg.K_h)
        self.assertEqual(pair.target, "P2")
        self.click(join_preview.NEXT.center)
        self.click(join_preview.PARALLEL.center)
        for ref in ("P2", "P3", "P2"):
            self.move(self.point(b.end_hole(pin_end(ref, "A" if ref == "P2" else "1"))))
            self.draw(.03)
            self.assertEqual(pair.target, "P3")
        self.assertEqual(a.design(), before)
        expected = b.layout.wires | set(pair.added)
        for w in pair.added:
            path = b.wire_path(w)
            self.assertFalse(b.rect("P2").clipline(path[2], path[3]))
        self.click(join_preview.CONNECT.center)
        self.assertEqual(b.layout.wires, expected)
        self.assertEqual(len(a.edits.past), 1)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(a.design(), before)
        self.key(pg.K_y, pg.KMOD_CTRL)
        self.assertEqual(a.bench.layout.wires, expected)
        self.assertEqual(a.bench.layout.colors[wire], "Violet")

    def test_enter_or_escape_cannot_turn_a_late_connect_click_into_a_run(self):
        a = self.app
        self.branch_parts()
        before = deepcopy(a.design())
        for code in (pg.K_ESCAPE, pg.K_RETURN):
            pair = self.preview_series()
            self.send(pg.KEYDOWN, key=pg.K_TAB, mod=0)
            self.send(pg.KEYDOWN, key=pg.K_DOWN, mod=0)
            self.move(join_preview.CONNECT.center)
            self.key(code, dt=.015)
            self.click(join_preview.CONNECT.center)
            self.assertFalse(a.error)
            self.assertIsNone(a.edits.join_mode)
            self.assertEqual((a.view, pair.target, pair.mode), ("editor", "P3", "parallel"))
            if code == pg.K_ESCAPE:
                self.assertEqual(a.design(), before)
            else:
                self.assertEqual(len(a.edits.past), 1)
                self.assertTrue(set(pair.added) <= a.bench.layout.wires)

    def test_incompatible_series_does_not_choose_a_different_part(self):
        a = self.app
        b = self.branch_parts()
        b.layout.positions[a.place_part("100 nF capacitor")] = (0, 11, 7)
        b.refresh()
        before = deepcopy(a.design())
        pair = self.preview_series()
        self.click(join_preview.PARALLEL.center)
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertEqual(pair.target, "P4")
        self.click(join_preview.SERIES.center)
        self.assertEqual((pair.mode, pair.target), ("parallel", "P4"))
        self.assertIn("LED", a.notice)
        self.key(pg.K_TAB)
        self.key(pg.K_UP)
        self.assertEqual((pair.mode, pair.target), ("series", "P2"))
        self.key(pg.K_ESCAPE)
        self.assertEqual(a.design(), before)

    def test_held_branch_survives_pan_zoom_and_cancellation_across_boards(self):
        a = self.app
        b = self.branch_parts()
        page = b.layout.add_board()
        b.layout.positions["P3"] = (page, 8, 2)
        b.refresh()
        b.zoom(2, b.camera.screen(b.rect("P1").center))
        start = (deepcopy(a.design()), b.camera.zoom, b.camera.crop.copy(), b.page)
        pair = self.preview_series()
        self.click(join_preview.NEXT.center)
        self.assertTrue(b.camera.crop.contains(b.rect("P3")))
        pos = b.camera.screen(b.rect("P2").center)
        self.move(pos)
        self.send(pg.MOUSEWHEEL, x=0, y=1)
        self.send(pg.MOUSEBUTTONDOWN, pos=pos, button=2)
        self.move((pos[0]-45, pos[1]+10))
        self.send(pg.MOUSEBUTTONUP, pos=pos, button=2)
        self.move(b.camera.screen(b.rect("P2").center))
        self.assertEqual(pair.target, "P3")
        self.click(join_preview.CANCEL.center)
        self.assertEqual((a.design(), b.camera.zoom, b.camera.crop, b.page), start)
        self.assertFalse(a.edits.past)

    def test_cancel_refitted_branch_blocks_old_board_clicks_until_editor_draws(self):
        a = self.app
        b = self.branch_parts()
        page = b.layout.add_board()
        b.layout.positions["P3"] = (page, 8, 2)
        b.refresh()
        b.zoom(3, b.camera.screen(b.rect("P1").center))
        self.draw()
        before = deepcopy(a.design())
        saved = b.camera.crop.copy()
        ends = (hole(0, 5, 3), hole(0, 6, 3))
        positions = [self.point(end) for end in ends]
        pair = self.preview_series()
        self.key(pg.K_TAB)
        self.assertEqual(pair.target, "P3")
        self.assertNotEqual(b.camera.crop, saved)
        self.send(pg.KEYDOWN, key=pg.K_ESCAPE, mod=0)
        self.assertIsNone(a.edits.join_mode)
        self.assertEqual(b.camera.crop, saved)
        for pos in positions:
            self.move(pos)
            self.send(pg.MOUSEBUTTONDOWN, button=1, pos=pos)
            self.send(pg.MOUSEBUTTONUP, button=1, pos=pos)
            self.assertIsNone(b.pending)
        self.assertEqual(a.design(), before)
        self.draw()
        self.click(positions[0])
        self.assertEqual(b.pending, ends[0])
        self.key(pg.K_ESCAPE)
        self.assertEqual(a.design(), before)
        self.assertFalse(a.edits.past)

    def test_a_second_undo_waits_for_the_board_after_undo_closes_smart_join(self):
        a = self.app
        b = self.branch_parts()
        page = b.layout.add_board()
        b.layout.positions["P3"] = (page, 8, 2)
        b.refresh()
        self.draw()
        unconnected = deepcopy(a.design())
        for end in (hole(0, 5, 3), hole(0, 6, 3)):
            self.click(self.point(end))
        saved = deepcopy(a.design())
        self.assertNotEqual(saved, unconnected)
        self.assertEqual(len(a.edits.past), 1)
        b.zoom(3, b.camera.screen(b.rect("P1").center))
        self.draw()
        origin = b.camera.crop.copy()
        preview = self.preview_series()
        self.key(pg.K_TAB)
        self.assertEqual(preview.target, "P3")
        self.assertNotEqual(b.camera.crop, origin)

        for mod in (pg.KMOD_CTRL, pg.KMOD_GUI):
            self.send(pg.KEYDOWN, key=pg.K_z, mod=mod, repeat=False)
            self.send(pg.KEYUP, key=pg.K_z, mod=mod)
            self.assertIsNone(a.edits.join_mode)
            self.assertEqual((a.design(), len(a.edits.past), b.camera.crop), (saved, 1, origin))

        self.draw()
        self.key(pg.K_z, pg.KMOD_GUI)
        self.assertEqual((a.design(), len(a.edits.past)), (unconnected, 0))
        self.key(pg.K_y, pg.KMOD_CTRL)
        self.assertEqual((a.design(), len(a.edits.past)), (saved, 1))

    def test_series_branch_mouse_click_transfers_the_return_and_undo_restores_it(self):
        a = self.app
        b = self.branch_parts()
        before = deepcopy(a.design())
        pair = self.preview_series()
        expected = (b.layout.wires - set(pair.removed)) | set(pair.added)
        self.click(b.camera.screen(b.rect("P2").center))
        self.assertIsNone(a.edits.join_mode)
        self.assertEqual(b.layout.wires, expected)
        self.assertIn(normalized_wire(pin_end("P1", "K"), pin_end("P2", "A")), expected)
        self.assertIn(normalized_wire(hole(0, 3, TOP_MINUS), pin_end("P2", "K")), expected)
        self.assertEqual(len(a.edits.past), 1)
        self.key(pg.K_z, pg.KMOD_CTRL)
        self.assertEqual(a.design(), before)

    def test_parallel_branch_separates_both_jumpers_and_has_no_test_click_through(self):
        a = self.app
        b = self.branch_parts()
        pair = self.preview_series()
        self.click(join_preview.PARALLEL.center)
        paths = {wire: b.wire_path(wire) for wire in pair.added}
        self.assertEqual(len(paths), 2)
        for _ in range(2):
            self.send(pg.MOUSEBUTTONDOWN, button=1, pos=join_preview.CONNECT.center)
            self.send(pg.MOUSEBUTTONUP, button=1, pos=join_preview.CONNECT.center)
            self.draw(.04)
        self.assertEqual(a.view, "editor")
        self.assertFalse(a.error)
        self.assertEqual(len(a.edits.past), 1)
        for wire, path in paths.items():
            self.assertEqual(b.routes[wire], path)
            mid = tuple(round((a + z) / 2) for a, z in zip(path[2], path[3]))
            self.click(b.camera.screen(mid))
            self.assertEqual(b.selected_wire, wire)
            self.assertIsNone(b.pending)

    def test_branch_warning_rejects_a_short_and_keeps_other_targets_available(self):
        a = self.app
        b = self.branch_parts()
        b.layout.wires.add(normalized_wire(hole(0, 14, TOP_MINUS), pin_end("P2", "A")))
        b.refresh()
        before = deepcopy(a.design())
        pair = self.preview_series()
        self.key(pg.K_DOWN)
        self.assertIn("short", pair.issue)
        self.key(pg.K_RETURN)
        self.assertEqual(a.design(), before)
        self.assertFalse(a.edits.past)
        self.assertTrue(b.motion.frames)
        self.key(pg.K_TAB)
        self.assertEqual((pair.target, pair.issue), ("P3", ""))
        self.key(pg.K_RETURN)
        self.assertIsNone(a.edits.join_mode)
        self.assertEqual(len(a.edits.past), 1)

    def test_sideways_leds_keep_distinct_parallel_runs_even_with_reversed_pin_order(self):
        b = self.branch_parts()
        b.layout.turns.update(P1=3, P2=3)
        b.refresh()
        pair = self.preview_series()
        self.key(pg.K_DOWN)
        self.assertEqual(len(pair.added), 2)
        lanes = [b.wire_path(wire)[2][1] for wire in pair.added]
        self.assertGreaterEqual(abs(lanes[0] - lanes[1]), 20)

    def test_branch_dashes_move_or_hold_still_with_reduced_motion(self):
        a = self.app
        self.branch_parts()
        for still in (False, True):
            a.canvas.reduced_motion = a.settings["reduced_motion"] = still
            pair = self.preview_series()
            self.assertFalse(pair.issue)
            glints = set()
            self.key(pg.K_DOWN, dt=.001)
            for _ in range(9):
                self.draw(.04)
                glints.add(pg.image.tobytes(self.screen.subsurface(join_preview.ROUTE), "RGB"))
            self.assertEqual(len(glints) == 1, still)
            self.key(pg.K_UP)
            self.draw(.5)
            hashes = set()
            for _ in range(10):
                self.draw(.04)
                hashes.add(hash(pg.image.tobytes(self.screen.subsurface((360, 190, 175, 90)), "RGB")))
            self.assertEqual(len(hashes) == 1, still)
            self.key(pg.K_z, pg.KMOD_CTRL)
            self.assertIsNone(a.edits.join_mode)
            self.assertFalse(a.edits.past)

    def test_lost_focus_cancels_held_contact_drag_and_pan(self):
        b = self.app.bench
        for button in (1, 2):
            p = self.point(hole(0, 3, 2))
            self.send(pg.MOUSEBUTTONDOWN, pos=p, button=button)
            self.key(pg.K_F2)
            self.assertFalse(self.app.planner.panels)
            self.send(pg.WINDOWFOCUSLOST)
            self.send(pg.MOUSEBUTTONUP, pos=p, button=button)
            self.assertFalse(b.pending or b.box_start or b.camera.pan_start)
        self.key(pg.K_F2)
        self.send(pg.MOUSEBUTTONDOWN, pos=(125, 266), button=1)
        self.assertTrue(b.drag)
        self.send(pg.WINDOWFOCUSLOST)
        self.send(pg.MOUSEBUTTONUP, pos=SHELL.center, button=1)
        self.assertFalse(b.drag or b.armed or self.app.board)

    def test_partial_save_shows_both_results_and_retries_only_the_failed_board(self):
        app = self.app
        app.try_xor()
        battery = app.design()
        self.draw()
        self.click(window.LOGIC_BOARD.center)
        self.draw(.5)
        logic = app.campaign.sandbox
        with patch("battery_quest.sandbox.sandbox_save.save", side_effect=PermissionError):
            self.click(board_workspace.QUICK.center)
            self.assertTrue(logic.unsaved_edits)
            state = logic.snapshot()
            self.send(pg.QUIT)
            self.draw(.05)
        self.assertEqual(app.quit_prompt.names, ("battery board", "Logic board"))
        self.key(pg.K_TAB, pg.KMOD_SHIFT)
        self.assertEqual(app.quit_prompt.index, 2)
        with patch("battery_quest.workbench.game.save_board", side_effect=PermissionError):
            self.key(pg.K_RETURN)
            self.assertEqual(app.quit_prompt.failed, ("battery board",))
            self.assertFalse(logic.unsaved_edits)
            self.assertEqual(app.design(), battery)
            self.assertFalse(app.save_path.exists())
        with patch("battery_quest.sandbox.sandbox_save.save") as saved:
            self.key(pg.K_KP_ENTER)
            saved.assert_not_called()
        self.assertFalse(app.running)
        reopened = Workbench(self.screen, self.catalog, app.output_dir)
        reopened.open_sandbox()
        self.assertEqual(reopened.design(), battery)
        reopened.open_logic_board()
        self.assertEqual(reopened.campaign.sandbox.snapshot(), state)

    def test_logic_save_warning_survives_return_and_battery_save(self):
        app = self.app
        app.try_xor()
        battery = deepcopy(app.design())
        self.draw()
        self.click(window.LOGIC_BOARD.center)
        logic = app.campaign.sandbox
        with patch("battery_quest.sandbox.sandbox_save.save", side_effect=PermissionError):
            self.key(pg.K_n)
            self.assertTrue(logic.unsaved_edits)
            draft = logic.snapshot()
            self.click((58, 36))
        self.assertEqual(app.view, "editor")
        self.assertEqual(app.design(), battery)
        self.assertEqual(app.file_result.label, "Logic unsaved")
        self.assertTrue(app.file_result.failed)
        self.draw(5.1)
        with patch.object(app.canvas, "button", wraps=app.canvas.button) as buttons:
            self.draw()
        self.assertTrue(any(call.args[:2] == (window.LOGIC_BOARD, "Logic unsaved") for call in buttons.call_args_list))
        self.key(pg.K_s, pg.KMOD_CTRL)
        self.assertTrue(app.save_path.is_file() and logic.unsaved_edits)
        self.assertFalse(logic.path.exists())
        self.key(pg.K_l)
        self.click(app.workspace.save_status.rect.center)
        self.assertTrue(logic.path.is_file())
        self.assertEqual(logic.snapshot(), draft)
        self.click((58, 36))
        self.assertEqual(app.file_result.label, "Logic saved")
        self.assertEqual(app.design(), battery)

    def test_logic_return_reports_the_exit_retry_and_skips_unchanged_visits(self):
        app = self.app
        self.click(window.LOGIC_BOARD.center)
        logic = app.campaign.sandbox
        with patch("battery_quest.sandbox.sandbox_save.save", side_effect=PermissionError):
            self.key(pg.K_n)
        self.assertTrue(logic.unsaved_edits)
        self.click((58, 36))
        self.assertFalse(logic.unsaved_edits)
        self.assertEqual(app.file_result.label, "Logic saved")
        receipt = app.file_result
        self.draw(3.1)
        with patch("battery_quest.sandbox.sandbox_save.save") as save:
            self.key(pg.K_l)
            self.click((58, 36))
        save.assert_not_called()
        self.assertIs(app.file_result, receipt)
        self.assertFalse(receipt.visible(app))

    def test_quit_focus_moves_and_resets_on_focus_loss_without_accepting_a_held_key(self):
        app = self.app
        app.try_xor()
        for reduced in (False, True):
            app.canvas.reduced_motion = reduced
            self.draw()
            self.send(pg.QUIT)
            self.draw(.01)
            self.assertEqual(app.quit_prompt.index, 0)
            self.key(pg.K_RIGHT, dt=.025)
            self.assertEqual(app.quit_prompt.index, 1)
            frames = set()
            for _ in range(10):
                self.draw(.024)
                frames.add(pg.image.tobytes(self.screen.subsurface(PANEL_BOX), "RGB"))
            self.assertEqual(len(frames) == 1, reduced)
            self.send(pg.KEYDOWN, key=pg.K_SPACE, mod=0, repeat=True)
            self.send(pg.KEYDOWN, key=pg.K_RETURN, mod=pg.KMOD_CTRL)
            self.assertTrue(app.running and app.quit_open)
            self.send(pg.WINDOWFOCUSLOST)
            self.move(CHOICES[1].center)
            self.assertEqual(app.quit_prompt.index, 0)
            self.key(pg.K_RETURN)
            self.assertTrue(app.running and not app.quit_open)
            self.assertFalse(app.save_path.exists())
            self.assertTrue(app.pending_quit_saves())

    def test_retry_settings_preserves_the_previous_file_and_same_option_across_quit(self):
        app = self.app
        app.try_xor()
        self.draw()
        self.key(pg.K_F10)
        self.key(pg.K_DOWN)
        self.key(pg.K_SPACE)
        original = app.settings_path.read_bytes()
        self.key(pg.K_DOWN)
        with patch.object(Path, "replace", side_effect=PermissionError):
            self.key(pg.K_SPACE)
            self.assertTrue(app.settings_error)
            self.assertEqual(original, app.settings_path.read_bytes())
            self.send(pg.QUIT)
            self.draw()
            self.key(pg.K_ESCAPE)
            self.assertTrue(app.settings_open)
            self.assertEqual(app.setting_index, 2)
        self.key(pg.K_r)
        self.assertFalse(app.settings_error)
        restored = Workbench(self.screen, self.catalog, app.output_dir)
        self.assertEqual(restored.settings, app.settings)
        self.assertNotEqual(original, app.settings_path.read_bytes())
        self.key(pg.K_ESCAPE)
        self.assertTrue(app.pending_quit_saves())

    def test_save_shortcut_and_dismissing_a_panel_leave_every_contact_intact(self):
        app = self.app
        supplied = app.board.wiring.wires.copy()
        self.click(self.point(hole(0, 6, 1)))
        self.click(self.point(hole(0, 10, 8)))
        jumper = normalized_wire(hole(0, 6, 1), hole(0, 10, 8))
        self.assertEqual(app.board.wiring.wires, supplied | {jumper})
        self.send(pg.QUIT)
        self.draw(.01)
        for _ in range(2):
            self.send(pg.MOUSEBUTTONDOWN, pos=CHOICES[0].center, button=1)
            self.send(pg.MOUSEBUTTONUP, pos=CHOICES[0].center, button=1)
            self.draw(.025)
        self.assertFalse(app.quit_open or app.bench.pending or app.bench.box_start)
        self.key(pg.K_F10)
        p = self.point(hole(0, 3, 2))
        for _ in range(2):
            self.send(pg.MOUSEBUTTONDOWN, pos=p, button=1)
            self.send(pg.MOUSEBUTTONUP, pos=p, button=1)
            self.draw(.025)
        self.assertFalse(app.settings_open or app.bench.pending or app.bench.box_start)
        self.click(self.point(hole(0, 9, 6)))
        pending = app.bench.pending
        self.assertTrue(pending)
        with patch("battery_quest.workbench.game.save_board", side_effect=PermissionError):
            self.key(pg.K_s, pg.KMOD_CTRL)
            self.assertTrue(app.battery_write_error)
        self.key(pg.K_s, pg.KMOD_CTRL)
        self.assertFalse(app.battery_write_error)
        self.assertTrue(app.save_path.exists())
        self.assertEqual(app.bench.pending, pending)
        self.assertEqual(app.board.wiring.wires, supplied | {jumper})
        self.assertFalse(app.pending_quit_saves())

    def test_guide_list_and_camera_keep_both_ends_clear(self):
        self.click(window.GUIDE.center)
        g, b = self.app.lesson, self.app.bench
        self.assertEqual(b.camera.frame, GUIDED)
        self.click(LIST.center)
        self.click(CARD.center)
        self.assertFalse(g.armed or g.show_list)
        for step in STEPS:
            self.click(CARD.center)
            self.click(g.target.center)
            for lead in step.leads:
                self.click(g.point(lead[1]))
                self.click(LIST.center)
                self.key(pg.K_ESCAPE)
                self.assertEqual(b.pending, lead[1])
                area = pg.Rect(0, 0, 80, 120)
                area.center = g.position
                for end, h in b.pad_holes.items():
                    if h[1] == b.page:
                        self.assertFalse(area.inflate(12, 12).collidepoint(g.point(end)))
                self.click(g.point(lead[0]))
                self.assertIn(normalized_wire(*lead), b.layout.wires)
        self.assertTrue(g.finished)
        self.assertEqual(len(b.nets.powered), 8)
        self.click((1120, 672))
        self.assertEqual(b.camera.frame, window.LARGE)

    def test_reduced_motion_stays_steady_when_editing(self):
        app, b = self.app, self.app.bench
        app.settings["reduced_motion"] = app.canvas.reduced_motion = True
        self.key(pg.K_F2, dt=.01)
        self.assertEqual(b.camera.frame, SHELL)
        self.key(pg.K_F2, dt=.01)
        self.assertEqual(b.camera.frame, window.LARGE)
        self.click(self.point(hole(0, 3, 1)))
        self.click(self.point(hole(0, 12, 9)))
        self.assertFalse(b.motion.frames or b.motion.paths)
        snapshot = pg.image.tobytes(self.screen, "RGB")
        self.draw(.24)
        self.assertEqual(snapshot, pg.image.tobytes(self.screen, "RGB"))
