"""Test both directions of the border trace while the destination stays interactive."""

import pygame as pg

from battery_quest.island.island_table import TABLE_BUTTON
from battery_quest.workbench import table_motion
from tests.island.test_board_workspace import BoardWindowFixture, board, ui


class LiveTableTurn(BoardWindowFixture):
    def frame(self, delay=.46):
        self.app.advance(delay)
        self.app.present(delay)

    def test_open_and_reverse_with_a_wire_in_hand(self):
        self.begin(8)
        self.use(board.point(self.g.pins["P1"]))
        g, turn = self.g, self.app.transition
        held = g.start, g.snapshot(), g.past[:], g.hints
        self.assertTrue(g.start)
        self.key(pg.K_F4)
        self.use(TABLE_BUTTON.center, delay=.02)
        self.assertEqual(g.mode, "table")
        self.assertAlmostEqual(turn.table_elapsed, .02)
        self.assertIsNone(turn.outgoing)
        self.key(pg.K_LSHIFT, delay=.05)
        self.assertAlmostEqual(turn.table_elapsed, .07)
        self.key(pg.K_ESCAPE, delay=.03)
        self.assertAlmostEqual(turn.table_elapsed, .03)
        self.assertEqual(g.mode, "play")
        self.assertEqual((g.start, g.snapshot(), g.past, g.hints), held)
        self.key(pg.K_F4)
        self.assertIsNone(turn.table_elapsed)
        self.assertEqual(self.ui.drawer, "tasks")
        self.use(TABLE_BUTTON.center, delay=.016)
        self.assertIsNotNone(turn.table_elapsed)
        self.frame(table_motion.TIME)
        self.assertIsNone(turn.table_elapsed)
        self.key(pg.K_ESCAPE)
        self.assertEqual((g.start, g.snapshot(), g.past, g.hints), held)

    def test_live_clock_takes_input_on_first_painted_frame_in_both_motion_modes(self):
        self.begin(40, wired=True)
        g, turn = self.g, self.app.transition
        self.key(pg.K_F2)
        for steady in (False, True):
            self.app.settings["reduced_motion"] = g.c.reduced_motion = steady
            self.click(TABLE_BUTTON.center, delay=.016)
            self.assertEqual(turn.table_elapsed is None, steady)
            before = g.bits["Q0"]
            self.key(pg.K_1, delay=.01)
            self.assertIsNone(turn.table_elapsed)
            self.key(pg.K_t, delay=.01)
            self.assertEqual(g.bits["Q0"], 1 - before)
            self.key(pg.K_ESCAPE, delay=.016)
            self.assertEqual(turn.table_elapsed is None, steady)
            self.assertTrue(self.ui.panels)
            self.frame()

    def test_pulses_leave_labels_buttons_and_board_contacts_clear(self):
        screen = pg.Surface((1280, 784))
        for rect, opening in ((pg.Rect(209, 40, 862, 704), True),
                              (board.BOARD, False), (ui.LARGE, False)):
            inside = rect.inflate(-10, -10)
            background = pg.image.tobytes(screen.subsurface(inside), "RGB")
            explain = pg.image.tobytes(screen.subsurface(ui.QUICK_EXPLAIN), "RGB")
            positions = set()
            for step in range(20):
                screen.fill("black")
                table_motion.draw_border(screen, rect, opening, step / 20)
                self.assertEqual(pg.image.tobytes(screen.subsurface(inside), "RGB"), background)
                if rect == ui.LARGE:
                    self.assertEqual(pg.image.tobytes(screen.subsurface(ui.QUICK_EXPLAIN), "RGB"), explain)
                dots = pg.mask.from_threshold(screen, pg.Color(table_motion.GOLD), (1, 1, 1, 255))
                positions.update(box.center for box in dots.get_bounding_rects())
            self.assertGreater(len(positions), 26)
            screen.fill("black")
