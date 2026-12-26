"""Keep board and gate practice controls with the last painted Mini datasheet."""

from battery_quest.island import gate_practice, island_guide
from battery_quest.island.gate_focus import SHEET
from tests.island.test_board_workspace import BoardWindowFixture, pg


class GateSheetHandoff(BoardWindowFixture):
    def frame(self, delay=.42):
        self.app.advance(delay)
        self.app.present(delay)

    def test_practice_and_board_need_their_first_frame_before_shared_keys(self):
        self.begin(8, wired=True)
        self.key(pg.K_F2)
        g, turn = self.g, self.app.transition
        first, _ = gate_practice.input_rects(
            island_guide.practice_area(g.level).top + 64,
            next(module for module in g.level.modules if module.op == "AND"),
        )
        board_button = self.ui.project(g.input_rect(1).center)
        self.assertIsNotNone(board_button)
        board_area = pg.Rect(0, 0, 60, 32)
        board_area.center = board_button

        for steady in (False, True):
            with self.subTest(steady=steady):
                self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                self.frame()
                baseline = (g.snapshot(), g.bits.copy(), g.past[:], g.future[:], g.hints)
                outgoing = pg.image.tobytes(g.c.screen.subsurface(first), "RGB")
                self.move(SHEET.center)
                self.press(SHEET.center)
                self.release(SHEET.center)
                self.assertEqual((g.mode, g.drawn_mode), ("sheet", "play"))

                self.player.meter_key(pg.K_1)
                self.player.meter_key(pg.K_KP2)
                self.assertEqual(g.pin_setting, 0)

                self.frame(.032)
                self.assertEqual(g.drawn_mode, "sheet")
                self.assertNotEqual(pg.image.tobytes(g.c.screen.subsurface(first), "RGB"), outgoing)
                self.assertIn(first, [rect for rect, _ in g.c.targets])
                if steady:
                    self.assertIsNone(turn.outgoing)
                else:
                    self.assertEqual(turn.outgoing.get_alpha(), 64)
                self.move(first.center)
                self.press(first.center)
                self.release(first.center)
                self.assertEqual(g.pin_setting, 2)

                self.frame()
                self.player.meter_key(pg.K_KP2)
                self.assertEqual(g.pin_setting, 3)
                self.frame()
                outgoing = pg.image.tobytes(g.c.screen.subsurface(board_area), "RGB")
                self.player.meter_key(pg.K_KP_ENTER if steady else pg.K_ESCAPE)
                self.assertEqual((g.mode, g.drawn_mode), ("play", "sheet"))
                self.player.meter_key(pg.K_KP2)
                self.player.meter_key(pg.K_ESCAPE)
                self.assertEqual((g.mode, g.drawn_mode), ("play", "sheet"))
                self.assertEqual((g.snapshot(), g.bits, g.past, g.future, g.hints), baseline)

                self.frame(.032)
                self.assertEqual(g.drawn_mode, "play")
                self.assertNotEqual(pg.image.tobytes(g.c.screen.subsurface(board_area), "RGB"), outgoing)
                if steady:
                    self.assertIsNone(turn.outgoing)
                    self.player.meter_key(pg.K_KP2)
                else:
                    self.assertEqual(turn.outgoing.get_alpha(), 64)
                    self.move(board_button)
                    self.press(board_button)
                    self.release(board_button)
                self.assertEqual(g.bits, {"A": 0, "B": 1})
                self.key(pg.K_KP2)
                self.assertEqual(g.bits, baseline[1])

    def test_lesson_remains_separate_from_first_frame_gate_practice(self):
        self.begin(8, wired=True)
        self.key(pg.K_F2)
        self.click((690, 36))
        self.key(pg.K_RETURN)
        g, turn = self.g, self.app.transition
        example = g.example
        board_bits = g.bits.copy()

        for steady in (False, True):
            with self.subTest(steady=steady):
                self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
                self.frame()
                example_bits = example.bits.copy()
                self.player.meter_key(pg.K_d)
                self.assertEqual((g.mode, g.drawn_mode), ("sheet", "lesson"))
                self.player.meter_key(pg.K_KP1)
                self.assertEqual(g.pin_setting, 0)

                self.frame(.032)
                self.assertEqual(g.drawn_mode, "sheet")
                if steady:
                    self.assertIsNone(turn.outgoing)
                else:
                    self.assertEqual(turn.outgoing.get_alpha(), 64)
                self.player.meter_key(pg.K_KP1)
                self.assertEqual(g.pin_setting, 2)
                self.frame()

                self.player.meter_key(pg.K_ESCAPE)
                self.assertEqual((g.mode, g.drawn_mode), ("lesson", "sheet"))
                self.player.meter_key(pg.K_KP2)
                self.assertEqual(example.bits, example_bits)
                self.frame(.032)
                if steady:
                    self.assertIsNone(turn.outgoing)
                else:
                    self.assertEqual(turn.outgoing.get_alpha(), 64)
                self.player.meter_key(pg.K_KP2)
                self.assertEqual(example.bits["B"], 1 - example_bits["B"])
                self.assertEqual(g.bits, board_bits)
                self.key(pg.K_KP2)
                self.assertEqual(example.bits, example_bits)
