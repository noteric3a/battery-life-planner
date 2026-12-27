"""Hover through the real selector screens, including a rewired multiplexer."""

from itertools import product
from unittest.mock import patch

from battery_quest.island import lesson_zoom, route_guide, selector_xray
from battery_quest.island.island_route import STORY
from tests.island.test_board_workspace import BoardWindowFixture, pg
from tests.island.test_island import build


class SelectorXrayTests(BoardWindowFixture):
    def setUp(self):
        super().setUp()
        self.mouse = self.enterContext(patch.object(pg.mouse, "get_pos", return_value=(0, 0)))
        self.draw = self.enterContext(patch.object(selector_xray, "draw", wraps=selector_xray.draw))
        self.g.best.update(dict.fromkeys(STORY[:26], 3))
        self.g.choose(14)
        self.frame(.9)
        self.key(pg.K_ESCAPE, .9)
        self.assertEqual(self.g.mode, "selector")

    def hover(self, pos, delay=.05):
        self.mouse.return_value = pos
        self.move(pos)
        self.draw.reset_mock()
        self.frame(delay)
        return [call.args[4] for call in self.draw.call_args_list]

    def state(self):
        g = self.g
        return g.snapshot(), g.bits.copy(), g.best.copy(), g.stage, g.hints, g.drafts.path.read_bytes()

    def test_enter_on_the_symbol_trace_the_wider_face_and_leave_without_editing(self):
        g = self.g
        before = self.state()
        center = lesson_zoom.point(g.selector, (842, 405))
        corner = lesson_zoom.point(g.selector, (910, 335))
        edge = lesson_zoom.point(g.selector, (967, 405))
        self.assertEqual(self.hover(corner), [])  # Above the sloping edge.
        self.assertEqual(self.hover(edge), [])
        self.assertEqual(self.hover(center), [(1, 0, 0, 0)])
        self.assertEqual(self.hover(edge), [(1, 0, 0, 0)])
        self.assertEqual(self.hover((100, 680)), [])
        self.assertEqual(self.state(), before)

    def test_pin_and_change_inputs_without_holding_the_cursor_over_the_symbol(self):
        g = self.g
        self.key(pg.K_x, repeat=True)
        self.assertFalse(g.selector.xray_pinned)
        self.key(pg.K_x)
        self.assertTrue(g.selector.xray_pinned)
        self.click(lesson_zoom.point(g.selector, route_guide.CONTROLS["A"].center))
        self.assertEqual(self.hover((0, 0)), [(1, 1, 0, 1)])
        self.key(pg.K_KP3)
        self.assertEqual(self.hover((0, 0)), [(0, 0, 0, 0)])
        self.key(pg.K_2)
        self.assertEqual(self.hover((0, 0)), [(0, 0, 1, 1)])
        self.click(lesson_zoom.point(g.selector, route_guide.XRAY.center))
        self.assertEqual(self.hover((0, 0)), [])
        self.assertEqual((g.stage, g.hints, g.live.inputs), (0, 0, "111"))

    def test_hide_at_the_outer_gate_waits_for_a_full_exit_before_hover_can_reopen(self):
        demo = self.g.selector
        self.key(pg.K_1)
        before = self.state()
        center = lesson_zoom.point(demo, (842, 405))
        edge = lesson_zoom.point(demo, (967, 405))
        self.click(lesson_zoom.point(demo, route_guide.XRAY.center))
        self.assertEqual(self.hover(edge), [(1, 1, 0, 1)])
        self.key(pg.K_x)
        self.assertFalse(demo.xray_pinned)
        self.assertEqual(self.hover(edge), [])
        self.assertEqual(self.hover(center, .7), [])
        self.assertEqual(self.hover(edge), [])
        self.assertEqual(self.hover(center), [])
        self.assertEqual(self.hover((0, 0)), [])
        self.assertEqual(self.hover(center), [(1, 1, 0, 1)])
        self.assertEqual(self.state(), before)

    def test_practice_hide_survives_zoom_and_x_can_reopen_without_leaving(self):
        self.key(pg.K_b)
        self.g.teach()
        self.frame(.9)
        demo = self.g.example
        self.key(pg.K_2)
        self.key(pg.K_3)
        before = self.state()
        pos = (772, 370)  # Inside the sloping symbol at both zoom sizes.
        for still in (False, True):
            self.app.settings["reduced_motion"] = self.g.c.reduced_motion = still
            for controls in (lesson_zoom.GUIDE, lesson_zoom.LARGE):
                with self.subTest(still=still, large=controls is lesson_zoom.LARGE):
                    if demo.controls is not controls:
                        self.key(pg.K_z)
                    self.assertEqual(self.hover(pos), [(0, 0, 1, 1)])
                    self.key(pg.K_x)
                    self.key(pg.K_x)
                    self.assertEqual(self.hover(pos), [])
                    self.key(pg.K_z)
                    self.assertIsNot(demo.controls, controls)
                    self.assertEqual(self.hover(pos), [])
                    self.key(pg.K_x)
                    self.assertEqual(self.hover(pos), [(0, 0, 1, 1)])
                    self.assertEqual(self.hover((0, 0)), [(0, 0, 1, 1)])
                    self.key(pg.K_x)
                    self.assertEqual(self.hover((0, 0)), [])
                    self.assertEqual(self.state(), before)

    def test_data_pulses_stop_at_the_closed_and_in_both_directions(self):
        self.key(pg.K_x)
        self.frame(.8)
        for select in (0, 1):
            if select:
                self.key(pg.K_3)
                self.frame(.8)
            for index, key in enumerate((pg.K_1, pg.K_2)):
                with self.subTest(select=select, index=index):
                    before = self.g.live.actual
                    with patch.object(selector_xray, "moving_bit", wraps=selector_xray.moving_bit) as pulse:
                        self.key(key, .02)
                        self.frame(.06)
                        self.frame(.20)
                        self.frame(.13)
                    starts = {call.args[1][0] for call in pulse.call_args_list}
                    side = 1 if index else -1
                    expected = {(842 - 116, 405 + 40 * side)}
                    if index == select:
                        expected.update(((842 + 43, 405 + 31 * side), (842 + 133, 405)))
                    self.assertEqual(starts, expected)
                    self.assertEqual(self.g.live.actual == before, index != select)
                    self.frame(.6)

    def test_selector_moves_the_control_and_the_new_route_even_when_both_inputs_are_zero(self):
        self.key(pg.K_x)
        self.frame(.8)
        for steady in (False, True):
            self.app.settings["reduced_motion"] = self.g.c.reduced_motion = steady
            with patch.object(selector_xray, "moving_bit", wraps=selector_xray.moving_bit) as pulse:
                self.key(pg.K_3, .02)
                for dt in (.05, .11, .12, .13):
                    self.frame(dt)
            starts = {call.args[1][0] for call in pulse.call_args_list}
            expected = {(842, 496), (741, 427), (807, 385),  # C, direct and inverted
                        (726, 445), (885, 436), (975, 405)}  # B, lower AND and OR
            self.assertEqual(starts, set() if steady else expected)
            self.assertEqual(self.g.live.actual, "0")
            self.frame(.6)

    def test_reference_cards_have_separate_examples_and_restore_the_live_view(self):
        self.key(pg.K_2)
        self.key(pg.K_x)
        before = self.state()
        self.key(pg.K_d)
        self.assertEqual(self.hover((365, 453)), [(1, 1, 0, 1)])
        self.assertEqual(self.hover((915, 453)), [(0, 0, 0, 0)])
        self.assertEqual(self.hover((640, 453)), [])
        self.key(pg.K_ESCAPE)
        self.assertEqual(self.hover((0, 0)), [(1, 0, 0, 0)])
        self.assertEqual(self.state(), before)

    def test_practice_at_both_sizes_and_reduced_motion(self):
        self.key(pg.K_b)
        self.g.teach()
        self.frame(.9)
        demo = self.g.example
        for controls in (lesson_zoom.GUIDE, lesson_zoom.LARGE):
            self.assertIs(demo.controls, controls)
            pos = lesson_zoom.point(demo, (842, 405))
            crop = pg.Rect(0, 0, 200, 160)
            crop.center = pos
            for still in (False, True):
                self.app.settings["reduced_motion"] = self.g.c.reduced_motion = still
                self.assertEqual(self.hover((0, 0), .6), [])
                self.assertEqual(self.hover(pos), [(1, 0, 0, 0)])
                self.frame(.14)  # The scan crosses the center of either zoom size.
                midway = pg.image.tobytes(self.g.c.screen.subsurface(crop), "RGB")
                self.frame(.65)
                last = pg.image.tobytes(self.g.c.screen.subsurface(crop), "RGB")
                self.assertEqual(midway == last, still)
            self.hover((0, 0))
            self.key(pg.K_z, .7)
        self.key(pg.K_x)
        self.key(pg.K_1)
        self.assertEqual(self.hover((0, 0)), [(1, 1, 0, 1)])
        self.assertEqual(self.g.live.inputs, "000")

    def test_all_rows_follow_the_physical_ands_even_when_swapped(self):
        g = self.g
        for swap in (False, True):
            if swap:
                self.key(pg.K_b)
                # The B branch now uses P, the A branch uses T, and R precedes L.
                plan = "B P1, C N1 P2, N T1, A T2, T O1, P O2, O R2, R1 L, K -"
                g.wires = dict.fromkeys(build(g.pins, plan, alternate=True), "Auto")
                g.update()
                g.open_selector()
                self.assertEqual(g.mode, "selector")
            for a, b, c in product((0, 1), repeat=3):
                for pin, bit in zip("ABC", (a, b, c), strict=True):
                    if g.bits[pin] != bit:
                        g.selector.toggle(pin)
                expected = (1 - c, a if not c else 0, b if c else 0, (a, b)[c])
                self.assertEqual(selector_xray.live(g), expected)
                self.assertEqual(selector_xray.example(a, b, c), expected)
                self.assertEqual(g.is_lit("L"), bool(expected[-1]))
        g.selector.board()
        g.remove(next(iter(g.wires)))
        self.assertFalse(g.can_select)
        self.assertIsNone(selector_xray.live(g))
