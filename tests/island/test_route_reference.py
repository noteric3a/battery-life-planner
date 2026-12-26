"""Exercise the two-position reference from the actual lesson controls."""

from unittest.mock import patch

from battery_quest.island import lesson_zoom, route_reference
from battery_quest.island.gate_focus import SHEET
from tests.island.test_board_workspace import BoardWindowFixture, pg


class RouteReferenceTests(BoardWindowFixture):
    def frame(self, delay=.65):
        self.app.advance(delay)
        self.app.present(delay)

    def test_sheet_shows_two_chosen_routes_and_only_back(self):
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
        self.assertEqual(g.c.targets, [(route_reference.BACK, g.back)])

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
