"""The first tutorial result belongs to the real board and its follow-up repair."""

from itertools import product

from battery_quest.common.wiring import hole, strip
from battery_quest.island import dock_transfer, spare_holes
from battery_quest.island.island_labs import ALL_LEVELS
from tests.island.test_board_workspace import BoardWindowFixture, board, pg


FIRST = hole(0, 6, 6)
WRONG = hole(0, 8, 6)
SECOND = hole(0, 8, 3)


class DockTransferChecks(BoardWindowFixture):
    def ready_board(self):
        """Skip the story and wire the original lantern through the actual editor."""
        self.player.click_stop(0)
        self.frame(.8)
        self.key(pg.K_ESCAPE, .8)
        for pin in ("+", "R1", "R2", "A", "K", "-"):
            self.use(board.point(self.g.pins[pin]))
        self.assertTrue(self.g.ready)

    def open_repair(self):
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertEqual(self.g.mode, "dock_transfer")
        return self.g.dock_transfer.repair

    def test_old_holes_stay_dark_and_queued_enter_cannot_finish(self):
        self.ready_board()
        g = self.g
        snapshot = g.snapshot()
        self.assertIn("for the spare lantern", g.dock.board_instruction(g.dock.next_step()))
        repair = self.open_repair()
        board_record = g.drafts.path.read_bytes()

        # The marked column from the Controls practice is empty on both sides.
        for h in (hole(0, 7, 1), hole(0, 7, 7)):
            self.click(dock_transfer.point(h))
        self.assertFalse(repair.lit or g.unlocked(1))
        self.key(pg.K_r)
        self.click(dock_transfer.point(FIRST))
        self.click(dock_transfer.point(WRONG))
        self.assertFalse(repair.lit or repair.outcome.short or repair.outcome.bare_leds)
        self.key(pg.K_h)
        self.move(dock_transfer.point(WRONG))
        self.assertTrue(g.dock_transfer.show_strip)
        self.assertEqual(repair.hover, WRONG)
        self.key(pg.K_z, mod=pg.KMOD_CTRL)
        self.assertEqual(repair.start, FIRST)
        self.player.click(dock_transfer.point(SECOND))
        self.player.meter_key(pg.K_RETURN)
        self.assertTrue(repair.lit)
        self.assertEqual(g.drafts.path.read_bytes(), board_record)
        self.assertNotIn(0, g.best)
        self.assertFalse(g.unlocked(1))
        self.frame()
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "play")
        self.assertIs(self.open_repair(), repair)
        self.assertTrue(repair.lit)
        self.assertFalse(g.unlocked(1))
        self.key(pg.K_RETURN)
        self.assertEqual((g.mode, g.best), ("win", {0: 0}))
        self.assertTrue(g.unlocked(1))
        self.assertEqual(g.snapshot(), snapshot)

    def test_cancel_and_resume_preserve_the_solved_tutorial_board(self):
        self.ready_board()
        snapshot = self.g.snapshot()
        repair = self.open_repair()
        self.click(dock_transfer.point(FIRST))
        self.key(pg.K_ESCAPE)
        self.assertEqual((self.g.mode, self.g.snapshot()), ("play", snapshot))
        self.assertIs(self.open_repair(), repair)
        self.assertEqual(repair.start, FIRST)
        self.key(pg.K_ESCAPE)
        self.g.show_map()
        self.frame()
        self.g = self.player.reopen_island()
        self.app = self.player.app
        self.app.attach_window()
        self.ui = self.app.workspace
        self.frame()
        self.player.click_stop(0)
        self.frame(.8)
        self.assertTrue(self.g.ready)
        self.assertEqual(self.g.snapshot(), snapshot)
        self.assertFalse(self.g.unlocked(1))
        restored = self.open_repair()
        self.assertIsNot(restored, repair)
        self.assertIsNone(restored.start)
        for key in (pg.K_w, pg.K_RIGHT, pg.K_UP, pg.K_RETURN,
                    pg.K_TAB, pg.K_LEFT, pg.K_LEFT, pg.K_RETURN):
            self.key(key)
        self.assertEqual((restored.start, restored.end), (hole(0, 8, 1), FIRST))
        self.assertTrue(restored.lit)
        self.assertFalse(self.g.unlocked(1))
        self.key(pg.K_RETURN)
        self.assertTrue(self.g.unlocked(1))

    def test_rescoring_a_veteran_tutorial_does_not_restart_onboarding(self):
        self.ready_board()
        self.g.best[0] = 0
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertEqual(self.g.mode, "win")
        self.assertTrue(self.g.unlocked(1))

    def test_rearranged_fixture_accepts_all_free_contacts_on_both_strips(self):
        lamp = ALL_LEVELS[0].modules[1]
        layout = spare_holes.DOCK
        repair = spare_holes.Repair(lamp, layout)
        clips = (strip(layout.resistor[1]), strip(layout.lamp[0]))
        ends = [[h for h in spare_holes.PADS if strip(h) == clip and h not in repair.occupied] for clip in clips]
        self.assertEqual(tuple(map(len, ends)), (4, 4))
        for first, second in product(*ends):
            for source, target in ((first, second), (second, first)):
                with self.subTest(source=source, target=target):
                    repair.reset()
                    repair.choose(source, 0)
                    repair.choose(target, 1)
                    self.assertTrue(repair.lit)
                    self.assertFalse(repair.outcome.short or repair.outcome.bare_leds)
