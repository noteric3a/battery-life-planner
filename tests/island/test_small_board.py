"""Read the small board and check its controls through the normal window events."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.common.console import font
from battery_quest.island.island_gauges import measurement
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui


class SmallBoardChecks(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.size = self.enterContext(patch.object(pg.display, "get_window_size", return_value=(640, 392)))

    def samples(self, region, count=8):
        part = self.app.canvas.screen.subsurface(region)
        result = set()
        for _ in range(count):
            result.add(pg.image.tobytes(part, "RGB"))
            self.frame(.035)
        return len(result)

    def test_letterboxes_use_the_smaller_axis_and_leave_recordings_alone(self):
        for size, small in (((640, 700), True), ((1300, 510), True), ((1280, 784), False)):
            self.size.return_value = size
            self.assertEqual(board_text.small_window(pg.display.get_surface()), small)
            self.assertFalse(board_text.small_window(pg.Surface(size)))

    def test_two_line_messages_keep_values_attached_to_units_and_skip_stray_dots(self):
        for text in ("Read 2.50 V across 330 Ω • Black on the top rail",
                     "Set the generator to 100 Hz. Measure the peak.",
                     "Floating output at O1. EN is high. • M returns to wiring. A = input B = enable"):
            width = 350 if len(text) < 60 else 648
            size, lines, _, extent = board_text.layout(text, width, 35, 24, 2)
            self.assertEqual(len(lines), 2)
            self.assertLessEqual(2 * extent + 2, 35)
            self.assertGreaterEqual(size, 16)
            self.assertTrue(all(font(size).size(line)[0] <= width for line in lines))
            self.assertFalse(lines[0].endswith("•"))
            self.assertFalse(lines[1].startswith(("•", "V ", "Ω ", "Hz.")))
            self.assertEqual(" ".join(lines), text.replace(" • ", " "))

    def test_same_keys_respond_without_waiting_on_keycap_animation(self):
        self.begin(7)
        g, w, c = self.g, self.ui, self.app.canvas
        self.assertTrue(c.small_window)
        self.key(pg.K_w)
        self.key(pg.K_TAB, delay=.01)
        target = w.contacts.target
        self.assertEqual(g.motion.contact_key, "TAB")
        self.assertGreaterEqual(self.samples((30, 709, 470, 20)), 4)
        self.key(pg.K_RIGHT, delay=.01)
        self.assertNotEqual(target, w.contacts.target)
        self.assertEqual(g.motion.contact_key, "ARROWS")
        new = w.contacts.target
        self.key(pg.K_RETURN, delay=.01)
        self.assertEqual((g.start, g.motion.contact_key), (new, "ENTER"))
        self.size.return_value = (1280, 784)
        self.frame(.01)
        self.assertFalse(c.small_window)
        self.assertEqual((g.start, w.contacts.target), (new, new))
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.start)
        self.assertIsNone(w.contacts.target)
        c.reduced_motion = self.app.settings["reduced_motion"] = True
        self.key(pg.K_w)
        self.key(pg.K_TAB, delay=.01)
        self.assertEqual(self.samples((30, 709, 470, 20)), 1)

    def test_drawer_legends_light_the_key_that_moves_focus_without_touching_live_inputs(self):
        self.begin(8, True)
        g, w = self.g, self.ui
        saved = g.snapshot()
        for key, drawer, cursor in ((pg.K_F4, "tasks", pg.K_TAB), (pg.K_F5, "tools", pg.K_RIGHT),
                                    (pg.K_F3, "parts", pg.K_RIGHT), (pg.K_c, "colors", pg.K_LEFT)):
            self.key(key)
            self.assertEqual(w.drawer, drawer)
            self.key(cursor, delay=.01)
            self.assertEqual(w.menu_keys.pressed, cursor)
            self.assertGreaterEqual(self.samples((128, 31, 648, 30)), 4, drawer)
            self.key(pg.K_ESCAPE)
            self.assertIsNone(w.drawer)
            self.assertEqual(g.snapshot(), saved)
        self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = True
        self.key(pg.K_c)
        self.key(pg.K_RIGHT, delay=.01)
        self.assertEqual(self.samples((128, 31, 648, 30)), 1)
        self.key(pg.K_2)
        self.assertIsNone(w.drawer)
        self.assertFalse(g.bits["B"])

    def test_gate_grows_without_displacing_buttons_or_pins_even_with_the_cursor_above_it(self):
        self.begin(8, True)
        g, w = self.g, self.ui
        contact = w.project(board.point(g.pins["P1"]))
        self.move(contact)
        self.frame(.03)
        self.frame(.61)
        self.assertIsNotNone(w.diagram)
        zoomed = w.diagram.w * w.diagram.h
        self.assertFalse(w.diagram.inflate(68, 68).collidepoint(contact))
        self.size.return_value = (1280, 784)
        self.frame()
        self.assertGreater(zoomed, w.diagram.w * w.diagram.h)
        self.assertEqual(contact, w.project(board.point(g.pins["P1"])))
        self.size.return_value = (640, 392)
        self.frame()
        for i in (0, 1):
            self.use(g.input_rect(i).center, delay=.02)
        self.assertEqual(g.live.actual, "1")

    def test_even_the_busiest_gate_card_leaves_the_four_pin_not_and_all_rails_clear(self):
        self.begin(50)
        g, w = self.g, self.ui
        for i, part in enumerate(g.level.modules):
            if not (part.enable or part.op == "AND" or part.label == "D flip-flop"):
                continue
            self.move(w.project(board.body(g, i).center))
            self.frame(.04)
            self.frame(.61)
            self.assertEqual(g.inspected_gate, i)
            self.assertIsNotNone(w.diagram)
            if part.label == "D flip-flop":
                self.assertLessEqual(w.diagram.bottom, ui.LARGE.top)
            else:
                self.assertTrue(ui.LARGE.contains(w.diagram))
            for pin, h in g.pins.items():
                self.assertFalse(w.diagram.inflate(46, 46).collidepoint(w.project(board.point(h))), (part, pin))
            for pad in board.RAIL_PADS.values():
                self.assertFalse(w.diagram.collidepoint(w.project(pad.center)))

    def test_each_probe_reports_its_own_voltage_and_swaps_before_the_sweep_finishes(self):
        self.begin(24, True)
        g, w = self.g, self.ui
        self.key(pg.K_m)
        self.use(board.point(g.pins["F2"]))
        self.assertEqual(w.lead_values(g, False), ["2.50 V", "—"])
        self.use(board.point(g.pins["-"]), delay=.01)
        self.assertEqual(w.lead_values(g, False), ["2.50 V", "0.00 V"])
        self.assertEqual(measurement(g)[-1], "2.50 V")
        self.key(pg.K_s, delay=.01)
        self.assertEqual(w.lead_values(g, False), ["0.00 V", "2.50 V"])
        self.assertEqual(measurement(g)[-1], "-2.50 V")
        self.assertGreaterEqual(self.samples((409, 1, 253, 26)), 5)
        self.app.settings["reduced_motion"] = self.app.canvas.reduced_motion = True
        self.key(pg.K_s, delay=.01)
        self.assertEqual(measurement(g)[-1], "2.50 V")
        self.assertEqual(self.samples((409, 1, 253, 26)), 1)
