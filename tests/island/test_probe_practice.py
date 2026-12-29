"""Play the hand-meter exercise through the campaign and Sandbox window."""

from unittest.mock import patch
from zlib import crc32

import pygame as pg

from battery_quest.common.console import GOLD, font
from battery_quest.common.wiring import LOWER_MINUS, TOP_MINUS, TOP_PLUS, hole
from battery_quest.island import island_board as board, probe_practice as practice
from battery_quest.island.island_gauges import measurement
from battery_quest.island.probe_motion import ProbeTravel
from battery_quest.workbench.board_workspace import TASKS, TRY_PROBES
from tests.island.test_board_workspace import BoardWindowFixture


def checksum(screen, rect):
    return crc32(pg.image.tobytes(screen.subsurface(rect), "RGB"))


class HandProbeChecks(BoardWindowFixture):
    def meter(self, n=24):
        self.begin(n, True)
        self.key(pg.K_m)
        self.assertEqual(self.g.tips, [])
        return self.g

    def burst(self, *keys):
        for key in keys:
            self.player.meter_key(key)
        self.frame(.01)

    def state(self, g):
        return (g.snapshot(), tuple(g.tips), g.manual_reading, g.moving_tip, g.view.crop.copy(),
                g.hints, g.measured, g.probe_index, self.ui.contacts.target, len(g.past))

    def test_echo_lifted_probe_marks_only_the_legal_contact_for_mouse_and_aim(self):
        self.app.settings["reduced_motion"] = self.g.c.reduced_motion = True
        g = self.meter(25)
        test, other, target = (board.point(g.pins[pin]) for pin in ("6", "2", "3"))
        self.use(test)
        self.use(other)
        self.use(other)
        self.assertEqual(g.moving_tip, 1)
        before = g.snapshot(), g.tips.copy(), g.manual_reading, g.measured, len(g.past)

        def landings():
            with patch.object(board, "draw_contacts", wraps=board.draw_contacts) as strokes:
                self.frame()
            return [rect.center for call in strokes.call_args_list
                    for rect, color, lift in call.args[2] if color == GOLD and not lift]

        self.move(self.ui.project(target))
        self.assertEqual(landings(), [target])
        self.key(pg.K_w)
        self.key(pg.K_LEFT)
        self.assertEqual(landings(), [other])
        self.move(self.ui.project(test))
        self.assertEqual(landings(), [other])  # A pointer pass does not clear keyboard Aim.
        self.use(test)
        self.assertTrue(g.tip_warning)
        self.assertEqual(landings(), [])
        self.assertEqual((g.snapshot(), g.tips, g.manual_reading, g.measured, len(g.past)), before)
        self.use(target)
        self.assertEqual(g.tips, [g.pins["6"], g.pins["3"]])
        self.assertEqual(measurement(g)[-1], "0.00 V")
        self.assertEqual(g.measured, 1)
        self.assertEqual(landings(), [])

    def test_double_click_on_last_reading_preserves_zero_and_returns_to_held_tip(self):
        g = self.meter(22)
        self.use(board.point(g.pins["+"]))
        self.use(board.point(g.pins["M"]))
        self.key(pg.K_TAB)
        before = self.state(g)
        for still in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = still
            for key in (None, pg.K_KP_ENTER, pg.K_ESCAPE):
                self.key(pg.K_F1)
                for expected in (5, -5, None, 0):
                    self.click(practice.ACTION.center, .03)
                    self.assertEqual(g.practice.value, expected)
                self.click(practice.ACTION.center, .01)
                self.assertEqual(g.mode, "controls")
                self.assertTrue(g.practice.end)
                self.assertEqual(g.practice.value, 0)
                if key:
                    self.key(key)
                else:
                    self.frame(.21)
                    self.click(practice.ACTION.center)
                self.assertEqual((g.mode, self.state(g)), ("play", before))

    def test_f1_keeps_the_aim_and_does_not_log_the_real_pair(self):
        g = self.meter(22)
        self.use(board.point(g.pins["+"]))
        self.use(board.point(g.pins["M"]))
        self.assertEqual(self.ui.lead_values(g, False), ["5.00 V", "1.00 V"])
        self.assertEqual(measurement(g)[-1], "4.00 V")
        self.burst(pg.K_TAB, pg.K_w, pg.K_RIGHT)
        self.assertIsNotNone(g.moving_tip)
        self.assertIsNotNone(self.ui.contacts.target)
        before = self.state(g)
        self.key(pg.K_F1)
        self.assertIsInstance(g.practice, practice.ProbePractice)
        self.assertIsNone(self.ui.contacts.target)
        for j, value in enumerate((5, -5, None, 0)):
            self.key(pg.K_RETURN)
            self.assertEqual((g.practice.value, g.practice.current), (value, j))
            self.assertEqual(g.measured, 0)
        self.assertTrue(g.practice.end)
        self.key(pg.K_RETURN, repeat=True)
        self.key(pg.K_KP_ENTER, mod=pg.KMOD_CTRL)
        self.assertEqual(g.mode, "controls")
        self.key(pg.K_KP_ENTER)
        self.assertEqual(self.state(g), before)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_s)
        self.assertEqual((g.measured, measurement(g)[-1]), (1, "-4.00 V"))

    def test_header_button_and_four_rows_keep_the_held_tip(self):
        g = self.meter()
        self.use(board.point(g.pins["F2"]))
        self.use(board.RAIL_PADS[LOWER_MINUS].center)
        self.assertEqual(self.ui.lead_values(g, False), ["2.50 V", "OPEN"])
        self.key(pg.K_TAB)
        self.assertEqual(g.moving_tip, 1)
        original = self.state(g)
        self.click(TRY_PROBES.center)
        self.assertEqual(g.mode, "controls")
        for i in (3, 1, 2, 0):
            self.click(practice.ROWS[i].center)
            self.assertEqual(g.practice.current, i)
        self.click(practice.ACTION.center)
        self.assertEqual((g.mode, self.state(g)), ("play", original))
        self.use(board.point(g.pins["F1"]))
        self.assertEqual(g.measured, 1)
        self.assertEqual(self.ui.lead_values(g, False), ["2.50 V", "2.50 V"])
        self.assertEqual(measurement(g)[-1], "0.00 V")

    def test_sandbox_practice_does_not_touch_autosave_or_disabled_not(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.key(pg.K_n)
        self.assertEqual(self.ui.lead_values(g, True), ["5.00 V", "0.00 V"])
        self.key(pg.K_2)
        self.assertEqual(self.ui.lead_values(g, True), ["FLOAT", "0.00 V"])
        original = g.snapshot(), g.path.read_bytes(), g.last_pair, g.manual_reading, g.bits.copy()
        self.click(TRY_PROBES.center)
        self.assertEqual(g.mode, "controls")
        self.burst(pg.K_1, pg.K_s, pg.K_3, pg.K_4)
        self.assertTrue(g.practice.end)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.snapshot(), g.path.read_bytes(), g.last_pair, g.manual_reading, g.bits), original)
        self.key(pg.K_2)
        self.assertEqual(g.manual_reading, "5.00 V")
        pair = g.tips.copy()
        self.key(pg.K_m)
        self.assertEqual(self.ui.sandbox_prompt(g), "")
        self.assertIsNone(self.ui.project(g.retest_button.center))
        self.key(pg.K_1)
        self.assertEqual(self.ui.sandbox_prompt(g), "")
        self.click(TASKS.center)
        self.use(g.retest_button.center)
        self.assertEqual((g.tips, g.manual_reading), (pair, "0.00 V"))
        self.key(pg.K_m)
        self.key(pg.K_1)
        self.key(pg.K_v)
        self.assertEqual((g.tips, g.manual_reading), (pair, "5.00 V"))

    def test_entire_practice_board_uses_actual_rail_and_free_contacts(self):
        g = self.meter()
        self.key(pg.K_F1)
        demo = g.practice
        self.assertGreater(len(practice.PADS), 100)
        for h in practice.PADS:
            self.assertEqual(practice.pad_at(practice.point(h)), h)
            reference = practice.LOW if h != practice.LOW else practice.GROUND
            demo.set_tips(g.c, (h, reference))
            expected = {TOP_PLUS: 5, TOP_MINUS: 0}.get(h[3])
            self.assertEqual(demo.value, expected, h)
            demo.swap(g.c)
            self.assertEqual(demo.value, None if expected is None else -expected, h)
        self.assertFalse(g.tips)
        self.assertEqual(g.measured, 0)

    def test_wrong_hole_retains_first_contact_until_valid_placement(self):
        g = self.meter()
        self.key(pg.K_F1)
        demo = g.practice
        for pad in (practice.HIGH, practice.HIGH):
            self.click(practice.point(pad))
        self.assertEqual(demo.tips, (practice.HIGH,))
        self.assertIn("Occupied", demo.instruction())
        self.click((148, 362))
        self.assertIn("square hole", demo.instruction())
        self.click(practice.point(practice.LOW))
        self.assertEqual(demo.value, 5)
        self.click(practice.SWAP.center)
        self.assertEqual(demo.value, -5)
        self.click(practice.MOVE[1].center)
        self.click(practice.point(practice.LOW))
        self.assertEqual((demo.value, demo.moving), (-5, 1))
        self.click(practice.point(practice.SPARE))
        self.assertIsNone(demo.value)
        self.assertIn("Black", demo.instruction())
        self.click(practice.MOVE[1].center)
        self.click(practice.point(practice.GROUND))
        self.assertEqual(demo.value, 0)
        self.assertTrue(demo.end)

    def test_arrows_and_key_bursts_keep_sockets_on_the_visible_board(self):
        g = self.meter()
        self.key(pg.K_F1)
        p = g.practice
        self.burst(pg.K_w, pg.K_RETURN, pg.K_w, pg.K_KP_ENTER)
        self.assertEqual(p.value, 5)
        self.burst(pg.K_TAB, pg.K_TAB, pg.K_w, pg.K_DOWN)
        self.assertEqual(p.moving, 1)
        self.assertEqual(p.value, 5)
        self.key(pg.K_RETURN)
        self.assertIn("no supply", p.instruction())
        self.burst(pg.K_BACKSPACE, pg.K_w)
        for direction in (pg.K_LEFT, pg.K_DOWN, pg.K_RIGHT, pg.K_UP):
            for _ in range(19):
                self.player.meter_key(direction)
                self.assertIn(p.aim, practice.PADS)
        self.burst(pg.K_1, pg.K_s, pg.K_3, pg.K_4, pg.K_r)
        self.assertEqual((g.mode, p.tips, p.seen, p.aim), ("controls", (), set(), None))

    def test_keyboard_reset_cannot_leave_via_a_stale_back_button(self):
        g = self.meter()
        self.key(pg.K_F1)
        self.burst(pg.K_1, pg.K_2, pg.K_3, pg.K_4)
        self.assertTrue(g.practice.end)
        self.player.meter_key(pg.K_r)
        self.press(practice.ACTION.center)
        self.release(practice.ACTION.center)
        self.frame(.01)
        self.assertEqual((g.mode, g.practice.tips), ("controls", ()))

    def test_travel_immediately_reverses_without_moving_real_contacts(self):
        g = self.meter()
        self.use(board.point(g.pins["F2"]))
        self.use(board.point(g.pins["-"]))
        original = self.state(g)
        self.key(pg.K_s, delay=.008)
        self.assertEqual(measurement(g)[-1], "-2.50 V")
        self.frame(.09)
        travel = g.motion.probes
        # The next frame begins one millisecond later. The old path advances up to that instant.
        p = [travel.position(i, g.time + .001) for i in (0, 1)]
        self.assertGreater(p[0].distance_to(p[1]), 24)
        self.key(pg.K_s, delay=.001)
        for i in (0, 1):
            self.assertEqual(travel.flights[i][2], p[i])
        self.assertEqual(self.state(g), original)
        self.frame(.6)
        self.assertFalse(travel.flights)

    def test_rapid_tips_never_bridge_unrelated_pages_or_old_board(self):
        travel = ProbeTravel()
        start, end = (200, 310), (600, 310)
        travel.paths((start, end), (end, start), 1.)
        middle = 1 + travel.flights[0][1] / 2
        self.assertGreater(travel.position(0, middle).distance_to(travel.position(1, middle)), 38)
        travel.paths((end, start), (None, None), middle)
        self.assertFalse(travel.flights)
        travel.paths((None, None), (start, end), middle)
        self.assertFalse(travel.flights)

    def test_moving_and_still_frames_for_swaps_and_rejected_landings(self):
        g = self.meter()
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            self.key(pg.K_F1)
            self.key(pg.K_1)
            self.key(pg.K_s, delay=.01)
            for action in ("swap", "miss"):
                if action == "miss":
                    self.key(pg.K_TAB)
                    self.click(practice.point(g.practice.tips[1]), delay=.01)
                samples = set()
                for dt in (.015, .043, .06, .09, .15):
                    self.frame(dt)
                    samples.add(checksum(g.c.screen, practice.SURFACE))
                self.assertEqual(len(samples) == 1, steady, (action, steady))
            self.key(pg.K_ESCAPE)
            self.assertFalse(g.tips)

    def test_probe_prompts_and_headers_fit_in_their_reserved_space(self):
        g = self.meter()
        self.key(pg.K_F1)
        p = g.practice
        labels = {p.instruction()}
        for i in range(4):
            p.example(g.c, i)
            labels.add(p.instruction())
            p.swap(g.c)
            labels.add(p.instruction())
            for tip in (0, 1):
                p.move(g.c, tip)
                labels.add(p.instruction())
        p.set_tips(g.c, (practice.SPARE, hole(0, 2, 2)))
        labels.add(p.instruction())
        p.set_tips(g.c, (practice.SPARE,))
        labels.add(p.instruction())
        p.step(pg.K_RIGHT)
        labels.add(p.instruction())
        for label in labels:
            self.assertLessEqual(font(16).size(label)[0], 448, label)

    def test_toggle_motion_inside_practice_retains_a_lifted_live_tip(self):
        g = self.meter()
        self.use(board.point(g.pins["F2"]))
        self.use(board.RAIL_PADS[TOP_MINUS].center)
        self.key(pg.K_TAB)
        self.key(pg.K_w)
        state = self.state(g)
        self.key(pg.K_F1)
        self.key(pg.K_1)
        self.key(pg.K_s, delay=.025)
        self.frame(.08)
        self.assertTrue(g.practice.travel.flights)
        original = checksum(g.c.screen, practice.SURFACE)
        self.key(pg.K_F10)
        self.assertTrue(self.app.settings_open)
        self.assertEqual(checksum(self.app.settings_scene, practice.SURFACE), original)
        self.key(pg.K_SPACE)
        self.key(pg.K_ESCAPE)
        self.assertTrue(g.c.reduced_motion)
        self.assertFalse(g.practice.travel.flights)
        self.assertEqual((g.mode, g.practice.value), ("controls", -5))
        frame = checksum(g.c.screen, practice.SURFACE)
        self.frame(.28)
        self.assertEqual(checksum(g.c.screen, practice.SURFACE), frame)
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.state(g), state)

    def test_sandbox_settings_resume_the_exact_practice_wire(self):
        self.g.open_logic_board()
        self.frame()
        g = self.g.sandbox
        self.key(pg.K_F1)
        self.burst(pg.K_w, pg.K_RETURN, pg.K_TAB)
        sample = g.practice
        before = sample.start, sample.aim, g.snapshot()
        self.key(pg.K_F10)
        self.assertTrue(self.app.settings_open)
        self.key(pg.K_F10)
        self.assertEqual(g.mode, "controls")
        self.assertEqual((sample.start, sample.aim, g.snapshot()), before)
        self.key(pg.K_RETURN)
        self.assertEqual(sample.end, before[1])
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.snapshot(), before[2])
