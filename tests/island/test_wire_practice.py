"""Play the Controls exercise in the actual window, with independent circuit checks."""

from itertools import product
from unittest.mock import patch
from zlib import crc32

from battery_quest.common.console import GOLD, font
from battery_quest.common.wiring import TOP_MINUS, TOP_PLUS, hole, normalized_wire
from battery_quest.island import wire_practice as demo
from battery_quest.island.island_circuit import Circuit
from battery_quest.island.island_labs import ALL_LEVELS
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


class WirePracticeChecks(BoardWindowFixture):
    def run_keys(self, *keys):
        for key in keys:
            self.player.meter_key(key)
        self.frame(.02)

    def test_double_click_on_connect_keeps_the_lit_lamp_and_parked_wire(self):
        self.begin(7)
        g = self.g
        for key in (pg.K_w, pg.K_TAB, pg.K_RETURN, pg.K_TAB):
            self.key(key)
        before = g.snapshot(), g.start, self.ui.contacts.target, len(g.past), g.hints
        for still in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = still
            for delay in (0, .04, .18):
                with self.subTest(still=still, delay=delay):
                    self.key(pg.K_F1)
                    for _ in range(3):
                        self.click(demo.ACTION.center, .02)
                    self.player.click(demo.ACTION.center)
                    if delay:
                        self.frame(delay)
                    self.click(demo.ACTION.center, .03)
                    self.assertEqual(g.mode, "controls")
                    self.assertEqual((g.practice.start, g.practice.end), (demo.R2, demo.A))
                    self.frame(.22)
                    self.click(demo.ACTION.center)
                    self.assertEqual(g.mode, "play")
                    self.assertEqual((g.snapshot(), g.start, self.ui.contacts.target, len(g.past), g.hints), before)

    def test_explicit_exit_and_direct_wiring_do_not_wait_for_the_button(self):
        self.begin(7)
        for key in (pg.K_RETURN, pg.K_KP_ENTER, pg.K_ESCAPE, None):
            self.key(pg.K_F1)
            for _ in range(4):
                self.click(demo.ACTION.center, .01)
            if key:
                self.key(key)
            else:
                self.click(demo.RESET.center, .01)
                for h in (demo.A, demo.R2):
                    self.click(demo.point(h), .01)
                self.click(demo.ACTION.center)
            self.assertEqual(self.g.mode, "play")

    def test_every_pair_of_marked_holes_agrees_with_the_campaign_solver(self):
        self.begin(0)
        self.key(pg.K_F1)
        sample = self.g.practice
        pins = {"+": hole(0, 1, TOP_PLUS), "-": hole(0, 1, TOP_MINUS),
                "R1": demo.R1, "R2": demo.R2, "A": demo.A, "K": demo.K}
        leads = [(hole(0, 2, TOP_PLUS), demo.R1), (demo.K, hole(0, 13, TOP_MINUS))]
        for first, second in product(demo.PADS, repeat=2):
            with self.subTest(contacts=(first, second)):
                self.player.meter_key(pg.K_r)
                for pad in (first, second):
                    self.press(demo.point(pad))
                    self.release(demo.point(pad))
                solved = Circuit(ALL_LEVELS[0], pins, [*leads, (first, second)])
                self.assertEqual(sample.start, first)
                self.assertEqual(bool(sample.end), "A" in solved.lit)
                self.assertEqual(bool(sample.miss), not sample.end)
        self.assertFalse(self.g.wires)

    def test_practice_while_holding_a_wire_restores_contact_zoom_undo_and_task(self):
        self.begin(7)
        g, w = self.g, self.ui
        for key in (pg.K_w, pg.K_TAB, pg.K_RETURN, pg.K_TAB):
            self.key(key)
        self.assertEqual((g.start, w.contacts.target), (g.pins["A"], g.pins["N1"]))
        original = g.snapshot(), len(g.past), g.hints, g.view.crop.copy()
        self.key(pg.K_F1)
        self.assertIsNone(w.contacts.target)
        self.assertEqual(g.practice.lamp.fixture, "moon")
        self.assertEqual(g.practice.labels[demo.A], "L")
        self.run_keys(pg.K_w, pg.K_RETURN, pg.K_TAB, pg.K_RETURN)
        self.assertEqual((g.practice.start, g.practice.end), (demo.R2, demo.A))
        self.key(pg.K_RETURN, repeat=True)
        self.key(pg.K_RETURN, mod=pg.KMOD_CTRL)
        self.assertEqual(g.mode, "controls")
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), len(g.past), g.hints, g.view.crop), original)
        self.assertEqual((g.start, w.contacts.target), (g.pins["A"], g.pins["N1"]))
        self.key(pg.K_RETURN)
        self.assertIn(normalized_wire(g.pins["A"], g.pins["N1"]), g.wires)

    def test_aim_in_reverse_and_recover_from_the_same_strip(self):
        self.begin(31, True)
        g = self.g
        self.key(pg.K_F1)
        self.click(demo.point(demo.PADS[8]))
        self.click(demo.point(demo.A))
        self.assertIn("Same strip", g.practice.instruction())
        self.assertIsNone(g.practice.end)
        self.click(demo.point(demo.K))
        self.assertIn("column 8", g.practice.instruction())
        self.run_keys(pg.K_w, pg.K_UP, pg.K_KP_ENTER)
        self.assertEqual((g.practice.start, g.practice.end), (demo.PADS[8], demo.PADS[1]))
        self.assertFalse(g.practice.miss)
        self.click(demo.RESET.center)
        self.assertFalse(g.practice.start or g.practice.end or g.practice.aim)
        self.click(demo.point(demo.PADS[2]))
        self.key(pg.K_ESCAPE)
        self.key(pg.K_F1)
        self.assertFalse(g.practice.start or g.practice.end)
        self.key(pg.K_RETURN)
        self.assertEqual(g.mode, "play")

    def test_mouse_aim_marks_a_usable_strip_without_overriding_keyboard_focus(self):
        self.begin(0)
        self.g.c.reduced_motion = True
        self.key(pg.K_F1)
        sample = self.g.practice

        def gold_marks():
            with patch.object(sample, "mark", wraps=sample.mark) as markers:
                self.frame(0)
            return [call.args[1] for call in markers.call_args_list if call.args[2] == GOLD]

        for first, wrong, next_pin, spare in ((demo.R2, demo.PADS[0], demo.A, demo.PADS[9]),
                                              (demo.A, demo.PADS[9], demo.R2, demo.PADS[0])):
            with self.subTest(first=first):
                self.key(pg.K_r)
                self.click(demo.point(first))
                self.move(demo.point(spare))
                self.assertEqual(gold_marks(), [demo.point(spare)])
                self.move(demo.point(wrong))
                self.assertEqual(gold_marks(), [demo.point(next_pin)])
                self.click(demo.point(wrong))
                self.assertIn("Same strip", sample.instruction())
                self.assertEqual((sample.start, sample.end), (first, None))
                self.key(pg.K_w)
                self.key(pg.K_TAB)
                self.assertEqual((sample.aim, gold_marks()), (first, [demo.point(first)]))
                self.key(pg.K_TAB)
                self.key(pg.K_RETURN)
                self.assertEqual((sample.start, sample.end), (first, next_pin))

    def test_recovering_mouse_aim_tracks_the_dashed_wire_after_a_miss(self):
        self.begin(0)
        self.g.c.reduced_motion = True
        self.key(pg.K_F1)
        sample = self.g.practice

        def shown_target(hole):
            pos = demo.point(hole)
            with patch.object(sample, "mark", wraps=sample.mark) as markers, \
                    patch.object(board, "draw_dashes", wraps=board.draw_dashes) as dashes:
                self.frame(0)
            route = dashes.call_args.args[1]
            self.assertIn(pos, (route[0], route[-1]))
            self.assertEqual([call.args[1] for call in markers.call_args_list if call.args[2] == GOLD], [pos])

        for first, wrong, pin, spare in ((demo.R2, demo.PADS[0], demo.A, demo.PADS[9]),
                                         (demo.A, demo.PADS[9], demo.R2, demo.PADS[0])):
            with self.subTest(first=first):
                self.key(pg.K_r)
                self.click(demo.point(first))
                self.click(demo.point(wrong))
                self.move(demo.point(spare))
                self.assertIn("Same strip", sample.instruction())
                self.assertEqual((sample.start, sample.end, sample.miss), (first, None, demo.point(wrong)))
                shown_target(spare)
                self.key(pg.K_w)
                self.move(demo.point(spare))
                self.assertEqual(sample.aim, pin)
                shown_target(pin)
                self.click(demo.point(spare))
                self.assertEqual((sample.start, sample.end, sample.miss), (first, spare, None))

    def test_control_keys_do_not_move_a_held_resistor_or_spend_a_hint(self):
        g = self.g
        g.begin(1)
        self.frame()
        for key in (pg.K_F3, pg.K_RIGHT, pg.K_RETURN, pg.K_LEFT, pg.K_r, pg.K_DOWN):
            self.key(key)
        self.assertEqual(g.moving, 1)
        slot = g.drop_at(g.pointer)
        self.assertTrue(board.is_vertical(slot))
        before = g.snapshot(), g.moving, g.hints, self.ui.landing_cursor
        self.key(pg.K_F1)
        self.run_keys(pg.K_w, pg.K_RETURN, pg.K_r)
        self.click((1068, 93))
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.snapshot(), g.moving, g.hints, self.ui.landing_cursor), before)
        self.assertEqual(g.drop_at(g.pointer), slot)
        self.key(pg.K_RETURN)
        self.assertEqual(g.slots, [None, slot])

    def test_sandbox_buttons_leave_the_parked_probes_and_autosave_unchanged(self):
        self.g.open_logic_board()
        self.frame()
        s = self.g.sandbox
        self.key(pg.K_n)
        self.assertEqual(s.manual_reading, "5.00 V")
        original = s.snapshot(), s.tips.copy(), s.path.read_bytes(), len(s.past)
        self.key(pg.K_F1)
        for _ in range(4):
            self.click(demo.ACTION.center)
        self.assertTrue(s.practice.end)
        self.click(demo.ACTION.center)
        self.assertEqual((s.mode, s.manual_reading), ("play", "5.00 V"))
        self.assertEqual((s.snapshot(), s.tips, s.path.read_bytes(), len(s.past)), original)
        self.key(pg.K_1)
        self.assertEqual(s.manual_reading, "0.00 V")

    def test_rendered_aim_error_trace_and_lamp_follow_motion_setting(self):
        self.begin(7)
        g = self.g
        for still in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = still
            self.key(pg.K_F1)
            for key in (pg.K_w, pg.K_RETURN, pg.K_RETURN, pg.K_TAB, pg.K_RETURN):
                self.key(key, delay=.01)
                frames = set()
                for dt in (.01, .052, .071, .106, .195):
                    self.frame(dt)
                    frames.add(crc32(pg.image.tobytes(g.c.screen.subsurface(demo.PANEL), "RGB")))
                self.assertEqual(len(frames) == 1, still, (key, still, len(frames)))
            self.assertTrue(g.practice.end)
            self.key(pg.K_ESCAPE)

    def test_practice_captures_a_drag_release_and_preserves_click_placement(self):
        self.begin(1)
        g = self.g
        initial = g.snapshot(), len(g.past)
        self.press(self.ui.project(board.body(g, 1).center))
        self.move(self.ui.project(board.block(6).center), (1, 0, 0))
        self.frame(.04)
        self.assertIsNotNone(g.drag)
        self.key(pg.K_F1)
        self.release(demo.point(demo.R2))
        self.click(demo.point(demo.A))
        self.click(demo.point(demo.R2))
        self.key(pg.K_ESCAPE)
        self.assertIsNone(g.drag)
        self.assertEqual(g.moving, 1)
        self.assertEqual((g.snapshot(), len(g.past)), initial)
        self.use(board.block(6).center)
        self.assertIsNone(g.moving)
        self.assertEqual(board.bay(g.slots[1]), board.bay(6))
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual((g.snapshot(), len(g.past)), initial)

    def test_help_during_a_switch_press_never_toggles_the_live_path(self):
        self.begin(3)
        g = self.g
        switch = next(i for i, m in enumerate(g.level.modules) if m.label == "Closed switch")
        pos = self.ui.project(board.body(g, switch).center)
        self.press(pos)
        self.frame(.02)
        self.assertEqual(g.switch_press, switch)
        self.key(pg.K_F1)
        self.release(pos)
        self.run_keys(pg.K_w, pg.K_RETURN, pg.K_TAB, pg.K_RETURN)
        self.key(pg.K_KP_ENTER)
        self.assertEqual(g.mode, "play")
        self.assertFalse(g.switch_open)
        self.assertIsNone(g.switch_press)
        self.click(pos, delay=.02)
        self.frame(.04)
        self.assertTrue(g.switch_open)
        self.assertTrue(0 < g.motion.position(g, None, g.switch_open) < 1)

    def test_reset_and_click_before_redraw_cannot_close_the_example(self):
        self.begin(1)
        g = self.g
        self.key(pg.K_F1)
        self.run_keys(pg.K_w, pg.K_RETURN, pg.K_TAB, pg.K_RETURN)
        self.assertTrue(g.practice.end)
        self.player.meter_key(pg.K_r)
        self.press(demo.ACTION.center)
        self.release(demo.ACTION.center)
        self.frame()
        self.assertEqual(g.mode, "controls")
        self.assertFalse(g.practice.start or g.practice.end or g.practice.aim)
        self.assertFalse(g.wires)

    def test_instructions_fit_beside_the_board_for_both_wiring_orders(self):
        self.begin(31)
        self.key(pg.K_F1)
        p = self.g.practice
        labels = set()
        for start in (demo.A, demo.R2):
            self.key(pg.K_r)
            labels.add(p.instruction())
            self.key(pg.K_w)
            labels.add(p.instruction())
            for pin in (demo.K, start, start):
                self.click(demo.point(pin))
                labels.add(p.instruction())
            for key in (pg.K_w, pg.K_TAB, pg.K_TAB, pg.K_RETURN):
                self.key(key)
                labels.add(p.instruction())
        self.assertGreaterEqual(len(labels), 9)
        for label in labels:
            self.assertLessEqual(font(16).size(label)[0], demo.PANEL.w - 26, label)

    def test_canceling_help_does_not_restore_a_part_to_a_restarted_level(self):
        g = self.g
        g.begin(1)
        self.frame()
        for code in (pg.K_F3, pg.K_RETURN, pg.K_RIGHT, pg.K_F1):
            self.key(code)
        self.assertTrue(self.ui.parked)
        g.begin(1)
        self.frame()
        self.assertIsNone(g.moving)
        self.assertFalse(self.ui.parked or self.ui.landing_cursor or g.c.keyboard_placement)
