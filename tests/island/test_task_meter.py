"""The live instruments in Tasks follow the probes and do not take a reading."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.common.wiring import hole, normalized_wire
from battery_quest.island import task_meter
from battery_quest.island.island_gauges import measurement
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui
from tests.island.test_island import BUILDS, build


class TaskMeterChecks(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(pg.display, "get_window_size", return_value=(640, 480)))

    def sheet(self):
        """Read only text inside the real visible drawer, excluding the backing sidebar."""
        with patch.object(board_text, "show", wraps=board_text.show) as text:
            self.key(pg.K_F4)
        self.assertEqual(self.ui.drawer, "tasks")
        return [" ".join(item.args[2].split()) for item in text.call_args_list
                if self.ui.cover.contains(pg.Rect(item.args[1]))]

    def test_both_drawer_edges_preserve_visible_cases_and_pins(self):
        for n in (5, 22, 23, 24, 25):
            with self.subTest(level=n):
                self.begin(n)
                g, w = self.g, self.ui
                g.wires = dict.fromkeys(build(g.pins, BUILDS[n], alternate=True), "Auto")
                g.update()
                self.assertFalse(g.circuit.error)
                self.frame()
                for zoom in (1, 1.25):
                    if zoom > 1:
                        self.move(w.project(board.point(g.pins["M"])))
                        self.app.event(pg.event.Event(pg.MOUSEWHEEL, x=0, y=1))
                        self.frame()
                    self.assertEqual(g.view.zoom, zoom)
                    saved = g.view.crop.copy(), g.snapshot(), g.measured, g.probe_index
                    self.sheet()
                    shadow = w.cover.union(w.cover.move(4, 5))
                    for i, part in enumerate(g.level.modules):
                        if part.label in ("Meter", "Wave source"):
                            visible = board.mounted_area(g, i).clip(g.view.crop)
                            self.assertTrue(visible)
                            self.assertFalse(shadow.colliderect(w.project_area(g, ui.LARGE, visible)))
                    self.key(pg.K_ESCAPE)
                    self.assertEqual((g.view.crop, g.snapshot(), g.measured, g.probe_index), saved)

    def test_zoomed_case_takes_priority_over_an_idle_contact(self):
        self.begin(5, True)
        g, w = self.g, self.ui
        meter = next(i for i, part in enumerate(g.level.modules) if part.label == "Meter")
        case = board.body(g, meter)
        g.view.change(5, case.center)
        g.view.crop.center = (case.centerx, case.centery - 12)
        g.view.crop.clamp_ip(board.BOARD)
        self.frame()
        saved = g.view.crop.copy()
        self.assertIn("2.50 V", self.sheet())
        face = w.project_area(g, ui.LARGE, case, margin=0)
        self.assertFalse(w.cover.union(w.cover.move(4, 5)).colliderect(face))
        self.assertEqual(g.view.crop, saved)

    def test_measured_tide_sign_and_subtracting_a_negative_rail(self):
        for n, red, black, first, second in ((22, "+", "M", "4.00 V", "-4.00 V"),
                                             (25, "Z", "+", "-10.00 V", "10.00 V")):
            self.begin(n, True)
            g = self.g
            self.key(pg.K_m)
            self.use(board.point(g.pins[red]))
            self.use(board.point(g.pins[black]))
            self.assertIn(first, self.sheet())
            self.assertEqual(g.measured, 0)
            self.key(pg.K_ESCAPE)
            self.key(pg.K_s)
            texts = self.sheet()
            self.assertIn(second, texts)
            self.assertIn("Red 1.00 V" if n == 22 else "Black (-5.00 V)", texts)
            self.assertEqual(g.measured, int(n == 22))
            self.key(pg.K_ESCAPE)

    def test_compact_sheet_keeps_an_open_and_a_moving_probe_distinct_from_zero(self):
        self.begin(25, True)
        g = self.g
        self.key(pg.K_m)
        g.touch_meter(hole(0, 29, 9))
        g.touch_meter(g.pins["Z"])
        self.frame()
        self.assertIn("OPEN", self.sheet())
        self.assertEqual(self.ui.cover.width, 936)
        self.key(pg.K_ESCAPE)
        g.move_tip(0)
        self.frame()
        self.assertIn("Last OPEN", self.sheet())
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.measured, g.moving_tip), (0, 0))
        g.touch_meter(g.pins["+"])
        self.frame()
        self.assertIn("10.00 V", self.sheet())

    def test_equal_voltage_is_real_and_a_bypassed_bridge_is_only_a_preview(self):
        self.begin(24, True)
        g = self.g
        self.key(pg.K_v)
        self.assertEqual(g.measured, 1)
        shown = self.sheet()
        for item in ("Red 2.50 V", "Black 2.50 V", "0.00 V"):
            self.assertIn(item, shown)
        self.key(pg.K_ESCAPE)
        for a, b, text in (("F1", "F2", "Preview 2.50 V"), ("+", "-", "SHORT")):
            g.wires[normalized_wire(g.pins[a], g.pins[b])] = "Auto"
            g.update()
            self.frame()
            self.assertIn(text, self.sheet())
            self.assertEqual((g.measured, g.probe_index), (0, 0))
            self.key(pg.K_ESCAPE)

    def test_trace_moves_only_when_live_and_keeps_earned_samples(self):
        self.begin(23, True)
        g, w = self.g, self.ui
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            before = g.drafts.path.read_bytes()
            with patch.object(task_meter, "compare", wraps=task_meter.compare) as chart:
                text = self.sheet()
            self.assertIn("M " + measurement(g)[2], text)
            self.assertNotIn("High · 2.33 V", text)
            diagram = chart.call_args.args[1]
            first = pg.image.tobytes(g.c.screen.subsurface(diagram), "RGB")
            self.frame(.76)
            self.assertEqual(first == pg.image.tobytes(g.c.screen.subsurface(diagram), "RGB"), steady)
            self.assertEqual((g.measured, g.probe_index, g.drafts.path.read_bytes()), (0, 0, before))
            self.key(pg.K_ESCAPE)
        self.app.settings["reduced_motion"] = g.c.reduced_motion = False
        self.key(pg.K_UP)
        text = self.sheet()
        self.assertIn("M 2.33 V", text)
        self.assertIn("High · 2.33 V", text)
        self.assertNotIn("Low · 1.00 V", text)
        first = pg.image.tobytes(g.c.screen.subsurface(diagram), "RGB")
        self.frame(1.9)
        self.assertEqual(first, pg.image.tobytes(g.c.screen.subsurface(diagram), "RGB"))
        self.key(pg.K_RETURN)
        self.assertIsNone(w.drawer)
        text = self.sheet()
        self.assertIn("M 1.00 V", text)
        self.assertIn("High · 2.33 V", text)
        self.assertIn("Low · 1.00 V", text)
        self.assertEqual((g.measured, g.probe_index), (2, 2))
