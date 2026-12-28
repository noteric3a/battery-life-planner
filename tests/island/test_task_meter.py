"""The live instruments in Tasks follow the probes and do not take a reading."""

from unittest.mock import patch

from battery_quest.common import board_text
from battery_quest.common.wiring import hole, normalized_wire
from battery_quest.island import task_meter
from battery_quest.island.island_gauges import measurement
from battery_quest.island.island_hint import HELP_BUTTON
from tests.island.test_board_workspace import BoardWindowFixture, board, pg, ui
from tests.island.test_island import BUILDS, build


class MeterHelpFixture(BoardWindowFixture):
    def connect(self, plan, *, spare=False):
        for wire in build(self.g.pins, plan, alternate=spare):
            for end in wire:
                self.use(board.point(end))
            self.assertIn(wire, self.g.wires)

    def lab_help(self, *, paid=0):
        g = self.g
        before = g.snapshot(), g.past.copy(), g.indication, g.measured, g.probe_index
        if not self.ui.panels:
            self.key(pg.K_F4)
        self.use(HELP_BUTTON.center, delay=.9)
        visit = g.hint_visit
        self.assertTrue(visit.manual)
        self.assertEqual((visit.paid, len(visit.lines)), (bool(paid), 2 if paid else 1))
        if paid:
            self.assertEqual(visit.title, f"Hint {paid}")
            self.assertNotRegex(" ".join(visit.lines), r"\b[RTUS][12]\b")
        for page in range(len(visit.lines)):
            self.key(pg.K_v)
            self.frame(20)
            self.assertIs(g.hint_visit, visit)
            self.assertEqual(visit.page, page)
            self.key(pg.K_RETURN, .9)
        self.assertIsNone(g.hint_visit)
        self.assertEqual((g.snapshot(), g.past, g.indication, g.measured, g.probe_index), before)
        return visit.illustration

    def reopen_second_hint(self):
        if not self.ui.panels:
            self.key(pg.K_F4)
        self.use(ui.REVIEW[1].center)
        saved = self.g.snapshot(), self.g.speech()
        level = self.g.number
        self.g = g = self.player.reopen_island()
        self.app = self.player.app
        self.app.attach_window()
        self.ui = self.app.workspace
        g.begin(level)
        self.assertTrue(g.drafts.restore(g))
        self.frame()
        self.assertEqual((g.shown_hint, g.hint_page, g.hints), (2, 1, 2))
        self.assertEqual((g.snapshot(), g.speech()), saved)
        return saved


class BridgeMeterChecks(MeterHelpFixture):
    def check_zero_case(self, plan, state):
        g = self.g
        self.begin(24)
        spare = state == "bypass"
        if spare:
            self.app.settings["reduced_motion"] = g.c.reduced_motion = True
            self.key(pg.K_F2)
        self.connect(plan, spare=spare)
        self.assertEqual(measurement(g)[2], "2.50 V")
        self.key(pg.K_m)
        for pin in ("F1", "F2"):
            self.use(board.point(g.pins[pin]))
        self.assertEqual((measurement(g)[2], g.measured), ("0.00 V", 0))
        self.assertNotIn("Swap tips", g.speech())
        self.key(pg.K_m)
        self.key(pg.K_RETURN)
        self.frame(10)
        self.key(pg.K_h, .9)
        self.assertFalse(g.hint_visit.paid)
        self.key(pg.K_ESCAPE, .9)
        self.assertEqual((g.hints, g.measured), (0, 0))
        for number in (1, 2):
            tip = self.lab_help(paid=number)
            self.assertEqual((tip.state, tip.volts), (state, 2.5))
            self.assertAlmostEqual(tip.bridge_voltage, 0)
            self.assertEqual(g.hints, number)
        saved = self.reopen_second_hint()
        g = self.g
        self.connect("+ R1")  # The old tip shorted one board and tied the other tap to 5 V.
        bad = g.live_paid_hint(2)
        self.assertEqual((bad.state, bad.volts), ("rail", 5) if spare else ("short", None))
        self.assertNotEqual(g.speech(), saved[1])
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), g.speech()), saved)
        if spare:
            g.remove(build(g.pins, "T1 S2", alternate=True)[0])
            self.frame()
        else:
            self.connect("T1 F1")
        self.assertTrue(g.has_task_help and not g.ready)
        self.assertEqual(self.lab_help().state, "balanced")
        if spare:
            self.key(pg.K_m)
            for pin in ("F2", "F1"):
                self.use(board.point(g.pins[pin]))
        else:
            self.key(pg.K_v)
        self.assertEqual((measurement(g)[2], g.measured), ("0.00 V", 1))
        self.assertAlmostEqual(self.lab_help().volts, 0)
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertEqual((g.mode, g.hints, g.best[24]), ("win", 2, 1))

    def test_open_bridge_zero_only_counts_after_the_missing_connection(self):
        self.check_zero_case("+ T2 S1, T1 R2 M, S2 U2 F2, R1 U1 -", "open")

    def test_bypassed_bridge_needs_separate_taps_before_reversed_probes_count(self):
        self.check_zero_case("+ T2 S1, T1 R1 F1 M, S2 U2 F2, R2 U1 -, T1 S2", "bypass")

    def test_equal_taps_can_be_too_high_for_the_lesson(self):
        self.begin(24)
        self.connect("+ T2 R1, T1 U2 F1 M, R2 S2 F2, S1 U1 -")
        tip = self.lab_help(paid=1)
        self.assertEqual((tip.state, tip.volts), ("wrong_level", 4.55))
        self.assertAlmostEqual(tip.bridge_voltage, 0)
        self.assertEqual(len(tip.sides), 2)
        for side in tip.sides:
            self.assertAlmostEqual(side.voltage, 50 / 11)
        self.key(pg.K_v)
        self.assertEqual(self.g.measured, 0)

    def test_mixed_dividers_keep_the_labs_polarity_when_hand_tips_swap(self):
        self.begin(24)
        g = self.g
        self.connect("+ T2 S1, T1 U2 F1 M, S2 R2 F2, R1 U1 -")
        # Each side has a 1 kΩ and 10 kΩ arm. Include both divider resistances in the load.
        difference = 5 * 9000 / 11000 * 330 / (330 + 2 * 1000 * 10000 / 11000)
        self.key(pg.K_m)
        for pin in ("F1", "F2"):
            self.use(board.point(g.pins[pin]))
        for number, reading in ((1, "0.63 V"), (2, "-0.63 V")):
            if number == 2:
                self.key(pg.K_s)
            before = g.tips.copy()
            tip = self.lab_help(paid=number)
            self.assertEqual((tip.state, tip.volts), ("unbalanced", 2.81))
            self.assertAlmostEqual(tip.bridge_voltage, difference)
            r, t, u, s = g.level.modules[:4]
            self.assertEqual([(side.upper, side.lower) for side in tip.sides], [(t, u), (s, r)])
            self.assertEqual((measurement(g)[2], g.tips, g.measured), (reading, before, 0))


class EchoMeterChecks(MeterHelpFixture):
    def test_echo_hand_readout_distinguishes_equal_voltage_from_the_target_pair(self):
        self.begin(25, wired=True)
        g = self.g
        wires = g.wires.copy()
        output = g.pins["6"]
        output_strip = hole(*output[1:3], 1)
        input_strip = hole(*g.pins["3"][1:3], 8)

        def take_reading(red, black, detail, value, measured):
            if g.tips:
                self.key(pg.K_BACKSPACE)
            self.use(board.point(red))
            self.use(board.point(black))
            with patch.object(board_text, "show", wraps=board_text.show) as shown:
                self.frame()
            texts = {" ".join(call.args[2].split()) for call in shown.call_args_list}
            self.assertIn(f"Red minus black • {value} • {detail}", texts)
            self.assertEqual((measurement(g)[2], g.measured, g.tips, g.wires), (value, measured, [red, black], wires))

        self.key(pg.K_m)
        take_reading(output, output_strip, "Both tips are on the same strip. Compare pins 6 and 3.", "0.00 V", 0)
        take_reading(output, g.pins["+"], "Compare pins 6 and 3 for this task.", "-2.50 V", 0)
        take_reading(input_strip, output_strip, "Between pins 6 and 3.", "0.00 V", 1)
        self.key(pg.K_s)
        self.assertEqual((g.tips, g.measured, g.check_caption), ([output_strip, input_strip], 1, "Finish level"))

    def check_echo_repair(self, plan, repair, state):
        g = self.g
        self.begin(25)
        spare = state == "load"
        if spare:
            self.app.settings["reduced_motion"] = g.c.reduced_motion = True
            self.key(pg.K_F2)
        self.connect(plan, spare=spare)
        self.key(pg.K_m)
        for pin in ("6", "3"):
            self.use(board.point(g.pins[pin]))
        self.assertEqual(measurement(g)[2], "0.00 V" if spare else "-2.50 V")
        if spare:
            self.assertNotIn("Swap tips", g.speech())
        self.key(pg.K_m)
        self.key(pg.K_RETURN)
        self.frame(10)
        self.key(pg.K_h, .9)
        self.assertFalse(g.hint_visit.paid)
        self.key(pg.K_ESCAPE, .9)
        self.assertEqual((g.hints, g.measured), (0, 0))
        for number in (1, 2):
            tip = self.lab_help(paid=number)
            self.assertEqual(tip.state, state)
            self.assertEqual(tip.input_voltage, 2.5)
            self.assertEqual(tip.output_voltage, 2.5 if spare else 0)
            self.assertEqual(tip.difference, tip.output_voltage - tip.input_voltage)
            self.assertIsNone(tip.load_current)
            self.assertEqual((g.hints, g.rating), (number, 3 - number))

        saved = self.reopen_second_hint()
        g = self.g
        self.connect("+ R1")  # Following the old tip shorts the rails or bypasses the divider.
        bad = g.live_paid_hint(2)
        self.assertEqual((bad.state, bad.volts), ("input", 5) if spare else ("short", None))
        self.assertNotEqual(g.speech(), saved[1])
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), g.speech()), saved)
        self.connect(repair, spare=spare)
        self.assertTrue(g.has_task_help and not g.ready)
        tip = self.lab_help()
        self.assertEqual((tip.state, tip.volts, tip.difference), ("correct", 2.5, 0))
        self.assertAlmostEqual(tip.load_current, .25)
        if spare:
            self.key(pg.K_m)
            for pin in ("3", "6"):
                self.use(board.point(g.pins[pin]))
        else:
            self.key(pg.K_v)
        self.assertEqual((measurement(g)[2], g.measured), ("0.00 V", 1))
        self.assertEqual(self.lab_help().volts, 0)
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertEqual((g.mode, g.hints, g.best[25]), ("win", 2, 1))

    def test_echo_open_feedback_has_a_grounded_load_but_no_driven_output(self):
        self.check_echo_repair("+ 7 T2, Z 4, T1 R2 3, 6 U2 M, R1 U1 -", "6 2", "feedback")

    def test_echo_equal_signals_do_not_prove_the_load_is_connected(self):
        self.check_echo_repair("+ 7 T2, Z 4, T1 R1 3, 6 2 U2 M, R2 -", "U1 -", "load")

    def test_echo_ground_is_not_the_negative_supply(self):
        self.begin(25)
        self.connect("+ 7 T2, - 4, T1 R1 3, 6 2 U2 M, R2 U1 -")
        tip = self.lab_help(paid=1)
        self.assertEqual((tip.state, tip.input_voltage, tip.output_voltage), ("power", 2.5, 0))
        self.assertEqual(tip.difference, -2.5)
        self.assertIsNone(tip.load_current)
        self.assertFalse(self.g.has_task_help)

    def test_echo_wrong_feedback_and_misplaced_meter_can_both_read_zero(self):
        for plan, state in (("+ 7 T2, Z 4, T1 R1 3, 6 3 U2 M, R2 U1 -", "feedback"),
                            ("+ 7 T2, Z 4, T1 R1 3 M, 6 2 U2, R2 U1 -", "meter")):
            with self.subTest(state=state):
                self.begin(25)
                self.connect(plan)
                tip = self.lab_help(paid=1)
                self.assertEqual((tip.state, tip.difference), (state, 0))
                if state == "feedback":
                    self.assertAlmostEqual(tip.output_voltage, 50 / 21)
                    self.assertIsNone(tip.load_current)
                self.key(pg.K_v)
                self.assertEqual(self.g.measured, 0)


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
