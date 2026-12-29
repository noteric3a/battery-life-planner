"""Exercise both real branch choices and the saved Coral Fork work orders."""

import json

from battery_quest.island import reef_check
from battery_quest.island.island_route import STORY
from tests.island.test_board_workspace import BoardWindowFixture, board, pg
from tests.island.test_island import BUILDS, build


LEVEL = reef_check.STOP
OTHER_SIDE = "+ A, K R2 T2, R1 T1 -"


class ReefCheckPlay(BoardWindowFixture):
    def wire_fork(self, other=False):
        self.begin(LEVEL)
        plan = OTHER_SIDE if other else BUILDS[LEVEL]
        for wire in build(self.g.pins, plan, alternate=other):
            for end in wire:
                self.use(board.point(end))
        self.assertTrue(self.g.ready)

    def check(self):
        self.key(pg.K_RETURN)
        self.frame(10)
        self.assertEqual(self.g.mode, "reef_check")
        return self.g.reef_check

    def test_copied_wires_and_repeated_check_cannot_complete_either_alternate_layout(self):
        for other in (False, True):
            with self.subTest(other_side=other):
                g = self.g
                g.best.pop(LEVEL, None)
                self.wire_fork(other)
                original = g.snapshot(), g.hints
                attempt = self.check()
                self.assertAlmostEqual(attempt.reading(0), 1000 * (5 - 1.9) / 340)
                for mask in (1, 2):
                    self.assertAlmostEqual(attempt.reading(mask), 1000 * (5 - 1.9) / 680)
                self.assertEqual(attempt.reading(3), 0)
                self.key(pg.K_RETURN)
                self.key(pg.K_l)
                self.assertEqual(attempt.last_test, (0, 0, False))
                self.key(pg.K_1)
                self.key(pg.K_2)
                self.click(reef_check.TESTS[0].center)
                self.assertEqual(attempt.last_test, (0, 3, False))
                self.assertEqual(attempt.receipts, [None, None])
                self.key(pg.K_1 if other else pg.K_2)
                self.click(reef_check.TESTS[0].center)
                self.assertEqual(attempt.receipts, [2 if other else 1, None])
                self.assertNotIn(LEVEL, g.best)
                self.key(pg.K_2 if other else pg.K_1)
                self.player.meter_key(pg.K_s)
                self.player.meter_key(pg.K_RETURN)  # Finish is still visibly disabled.
                self.assertEqual(attempt.receipts[1], 0)
                self.assertNotIn(LEVEL, g.best)
                self.frame()
                self.key(pg.K_KP_ENTER)
                self.assertEqual((g.mode, g.best[LEVEL]), ("win", 3))
                self.assertEqual((g.snapshot(), g.hints), original)

    def test_legacy_qualified_board_resumes_then_reloads_a_real_low_power_receipt(self):
        g = self.g
        prior = {number: int(number != 0) * 3 for number in STORY[:STORY.index(LEVEL)]}
        g.best.update(prior)
        g.path.write_text(json.dumps(prior), encoding="utf-8")
        self.wire_fork()
        g.show_map()
        self.assertNotIn("reef_check", g.drafts.boards[LEVEL])
        self.reopen()
        g = self.g
        self.assertEqual(g.mode, "play")
        attempt = self.check()
        self.key(pg.K_2)
        self.key(pg.K_l)
        self.key(pg.K_m)
        self.assertEqual(g.mode, "map")
        self.assertEqual(g.drafts.boards[LEVEL]["reef_check"], {"open": True, "opened": 2, "receipts": [2, None]})
        original = g.snapshot()
        self.reopen()
        g = self.g
        self.assertEqual(g.mode, "reef_check")
        restored = g.reef_check
        self.assertEqual(restored.state, (2, (2, None), None))
        self.assertIsNot(restored, attempt)
        self.assertEqual(g.snapshot(), original)
        self.key(pg.K_ESCAPE)
        self.assertEqual(g.mode, "play")
        self.assertEqual(g.drafts.boards[LEVEL]["reef_check"]["open"], False)
        self.check()
        self.key(pg.K_2)
        self.key(pg.K_s)
        self.key(pg.K_RETURN)
        self.assertEqual((g.mode, g.best[LEVEL]), ("win", 3))
        self.assertNotIn("reef_check", g.drafts.completed[LEVEL])

    def test_an_electrically_changed_board_and_invalid_saved_tests_get_no_receipts(self):
        self.wire_fork()
        g = self.g
        original = self.check()
        self.key(pg.K_s)
        self.assertEqual(original.receipts, [None, 0])
        self.key(pg.K_ESCAPE)
        for wire in tuple(g.wires):
            g.remove(wire)
        self.frame()
        for wire in build(g.pins, OTHER_SIDE):
            for end in wire:
                self.use(board.point(end))
        self.assertFalse(original.same_board(g.circuit))
        current = self.check()
        self.assertEqual(current.receipts, [None, None])
        forged = reef_check.ReefCheck.restore(g, {"opened": True, "receipts": [3, 2]})
        self.assertEqual(forged.state, (0, (None, None), None))

    def reopen(self):
        self.g = self.player.reopen_island()
        self.app = self.player.app
        self.app.attach_window()
        self.ui = self.app.workspace
        self.frame()
        self.player.click_stop(LEVEL)
        self.frame()
