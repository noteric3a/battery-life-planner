"""Exercise the two-position reference from the actual lesson controls."""

from unittest.mock import patch

from battery_quest.island import lesson_zoom, route_reference, selector_xray
from battery_quest.island.gate_focus import SHEET
from battery_quest.island.island_route import STORY
from tests.island.test_board_workspace import BoardWindowFixture, pg


class RouteReferenceTests(BoardWindowFixture):
    def frame(self, delay=.65):
        self.app.advance(delay)
        self.app.present(delay)

    def test_sheet_starts_with_two_simple_routes_and_an_optional_close_up(self):
        self.begin(14)
        g = self.g
        g.teach()
        self.frame()
        with (
            patch.object(route_reference, "center", wraps=route_reference.center) as labels,
            patch.object(route_reference, "symbol", wraps=route_reference.symbol) as diagrams,
        ):
            self.key(pg.K_d)
        self.assertEqual((g.mode, g.drawn_mode, g.sheet_return), ("sheet", "sheet", "lesson"))
        self.assertEqual([draw.args[3] for draw in diagrams.call_args_list], [0, 1])
        words = [draw.args[1] for draw in labels.call_args_list]
        self.assertLess(words.index("C = 0 picks A"), words.index("L = 1"))
        self.assertLess(words.index("C = 1 picks B"), words.index("L = 0"))
        self.assertEqual(words.count("A = 1"), 2)
        self.assertEqual(words.count("B = 0"), 2)
        self.assertEqual([r for r, action in g.c.targets], [route_reference.BACK, route_reference.XRAY])

    def test_compare_both_fixed_examples_without_changing_the_live_selector(self):
        g = self.g
        g.best.update(dict.fromkeys(STORY[:26], 3))
        g.choose(14)
        self.frame()
        self.key(pg.K_ESCAPE)
        for key in (pg.K_2, pg.K_3, pg.K_x):
            self.key(key)

        def state():
            return g.snapshot(), g.bits.copy(), g.stage, g.live.actual, g.selector.xray_pinned, g.drafts.path.read_bytes()

        before = state()
        self.assertEqual((g.live.actual, g.selector.xray_pinned), ("1", True))
        self.player.meter_key(pg.K_d)
        self.player.meter_key(pg.K_x)  # The live controls still own the visible frame.
        self.frame()
        with patch.object(selector_xray, "draw", wraps=selector_xray.draw) as trace:
            self.key(pg.K_x, repeat=True)
            self.key(pg.K_x, mod=pg.KMOD_CTRL)
            trace.assert_not_called()
            self.key(pg.K_x, .08)
            self.assertEqual(trace.call_args.args[4], (1, 1, 0, 1))
            self.assertLess(trace.call_args.args[5], 1)
            self.key(pg.K_RIGHT)
            self.key(pg.K_LEFT, repeat=True)
            self.assertEqual(trace.call_args.args[4], (0, 0, 0, 0))
            self.key(pg.K_LEFT)
            self.assertEqual(trace.call_args.args[4], (1, 1, 0, 1))
            self.click(route_reference.TABS[1].center)
            self.assertEqual(trace.call_args.args[4], (0, 0, 0, 0))
            self.key(pg.K_TAB)
            self.assertEqual(trace.call_args.args[4], (1, 1, 0, 1))
        self.click(route_reference.BACK.center)
        self.assertEqual(g.mode, "selector")
        self.assertEqual(state(), before)

    def test_enlarge_the_hovered_card_and_hide_until_the_pointer_leaves(self):
        self.begin(14)
        g = self.g
        self.app.settings["reduced_motion"] = g.c.reduced_motion = True
        g.teach()
        self.frame()
        self.key(pg.K_d)
        with (
            patch.object(pg.mouse, "get_pos", return_value=(915, 453)) as mouse,
            patch.object(selector_xray, "draw", wraps=selector_xray.draw) as trace,
        ):
            self.move(mouse.return_value)
            self.frame()
            self.assertEqual(trace.call_args.args[4], (0, 0, 0, 0))
            small = g.c.screen.subsurface((655, 343, 520, 282)).copy()
            self.key(pg.K_x, .02)
            self.assertEqual(trace.call_args.args[5], 1)
            large = g.c.screen.subsurface((120, 185, 1040, 564))
            self.assertEqual(pg.image.tobytes(large, "RGB"), pg.image.tobytes(pg.transform.scale_by(small, 2), "RGB"))
            trace.reset_mock()
            self.player.meter_key(pg.K_x)
            self.press(route_reference.TABS[0].center)
            self.release(route_reference.TABS[0].center)
            self.frame()
            self.frame()
            trace.assert_not_called()
            mouse.return_value = (0, 0)
            self.move(mouse.return_value)
            self.frame()
            mouse.return_value = (915, 453)
            self.move(mouse.return_value)
            self.frame()
            self.assertEqual(trace.call_args.args[4], (0, 0, 0, 0))
        self.click(route_reference.XRAY.center)
        self.assertIn(route_reference.TABS[0], [r for r, action in g.c.targets])
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "lesson")
        self.key(pg.K_d)
        self.assertNotIn(route_reference.TABS[0], [r for r, action in g.c.targets])

    def test_reference_returns_to_same_zoom_and_ignores_hidden_controls(self):
        self.begin(14)
        g = self.g
        board = g.snapshot(), g.bits.copy(), g.past.copy(), g.future.copy(), g.hints
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                g.teach()
                self.frame()
                demo = g.example
                self.key(pg.K_1)
                self.key(pg.K_z)
                self.assertIs(demo.controls, lesson_zoom.LARGE)
                lesson = demo.step, demo.bits.copy()

                self.player.meter_key(pg.K_d)
                self.assertEqual((g.mode, g.drawn_mode), ("sheet", "lesson"))
                self.player.meter_key(pg.K_KP2)
                self.assertEqual(g.pin_setting, 0)
                self.frame(.032)
                reference = g.sheet_module, g.pin_setting, g.pin_enabled
                for key in (pg.K_DOWN, pg.K_e, pg.K_KP2):
                    self.player.meter_key(key)
                self.assertEqual((g.sheet_module, g.pin_setting, g.pin_enabled), reference)

                self.player.meter_key(pg.K_ESCAPE)
                self.assertEqual((g.mode, g.drawn_mode), ("lesson", "sheet"))
                self.player.meter_key(pg.K_3)
                self.assertEqual((demo.step, demo.bits), lesson)
                self.frame(.032)
                self.assertIs(g.example, demo)
                self.assertIs(demo.controls, lesson_zoom.LARGE)

                self.click(demo.controls.sheet.center)
                self.assertEqual((g.mode, g.drawn_mode), ("sheet", "sheet"))
                self.click(route_reference.BACK.center)
                self.assertEqual((g.mode, g.drawn_mode), ("lesson", "lesson"))
                self.assertIs(demo.controls, lesson_zoom.LARGE)
                self.assertEqual((demo.step, demo.bits), lesson)
                self.assertEqual((g.snapshot(), g.bits, g.past, g.future, g.hints), board)
                self.key(pg.K_KP2)
                self.assertEqual(demo.bits["B"], 1 - lesson[1]["B"])

    def test_board_still_opens_the_real_part_datasheet(self):
        self.begin(14)
        self.key(pg.K_F2)
        g = self.g
        with patch.object(route_reference, "draw", wraps=route_reference.draw) as reference:
            self.click(SHEET.center)
        reference.assert_not_called()
        self.assertEqual((g.mode, g.drawn_mode, g.sheet_return), ("sheet", "sheet", "play"))
        first = g.sheet_module
        self.key(pg.K_DOWN)
        self.assertNotEqual(g.sheet_module, first)
