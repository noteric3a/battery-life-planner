"""Play Clock Tower through Signal Yard and its existing badge save."""

import json
import unittest
from unittest.mock import patch

from battery_quest.island import signal_deck, workshop, workshop_tower as tower, workshop_yard
from tests.island import test_fpga_entry as entry


pg = entry.pg
TOWER = "fpga.clock-tower"
TOWER_STOP = 4


class TowerJourney(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entry.FPGAEntry.setUpClass()
        cls.addClassCleanup(entry.FPGAEntry.doClassCleanups)

    def setUp(self):
        self.route = entry.FPGAEntry()
        self.addCleanup(self.route.doCleanups)
        self.route.setUp()
        self.game = self.route.game
        self.path = self.game.path.with_name("fpga-workshop.json")
        self.key, self.click, self.frame = self.route.key, self.route.click, self.route.frame

    def arrive(self, *, steady=False):
        g = self.game
        g.c.reduced_motion = self.route.app.settings["reduced_motion"] = steady
        self.frame(.5)
        self.key(pg.K_f)
        self.frame()
        self.click(signal_deck.WORKSHOP.center)
        self.frame()
        yard = g.deck.workshop
        self.assertEqual(yard.page, "yard")
        return yard

    def tick_rows(self, board, values, *, pointer=False):
        for q in values:
            if pointer:
                self.click(tower.TICK.center)
            else:
                self.key(pg.K_t)
            self.assertEqual((board.q, board.done), (q, False))

    def test_legacy_badges_and_unknown_id_survive_pointer_countdown_and_reset(self):
        older_badges = {
            "fpga.swap-edge", "fpga.counter-four", "fpga.digit-decoder", "fpga.parcel-shift",
            "fpga.future-station",
        }
        original = json.dumps({"version": 1, "badges": sorted(older_badges)}).encode()
        self.path.write_bytes(original)
        y = self.arrive(steady=True)
        self.assertEqual(y.focus, TOWER_STOP)
        self.assertEqual(self.path.read_bytes(), original)

        self.click(workshop_yard.HOUSES[TOWER_STOP].center)
        board = y.board
        self.assertIsInstance(board, tower.Tower)
        self.assertEqual(y.page, TOWER)
        self.key(pg.K_a)
        self.click(tower.T1.center)
        self.key(pg.K_t)
        self.key(pg.K_ESCAPE)
        self.assertIs(y.board, board)
        self.assertEqual((board.q, board.done), (0, False))
        self.assertIsNone(y.started)
        self.frame()
        # A hidden T0 edit would make this first visible edge change Q.
        self.click(tower.TICK.center)
        self.assertEqual(board.q, 0)
        self.click(tower.T0.center)
        for _ in range(3):
            self.click(tower.T1.center)
            self.assertEqual(board.q, 0)
        self.key(pg.K_t, mod=pg.KMOD_CTRL)
        self.key(pg.K_t, repeat=True)
        self.key(pg.K_x)
        self.assertEqual(board.q, 0)
        self.tick_rows(board, (3, 2, 1), pointer=True)
        self.assertFalse(board.done)
        self.assertEqual(self.path.read_bytes(), original)
        with patch.object(workshop, "write_progress", wraps=workshop.write_progress) as save:
            self.click(tower.TICK.center)
            save.assert_called_once()
        self.assertEqual((board.q, board.done), (0, True))
        earned = older_badges | {TOWER}
        self.assertEqual(workshop.read_badges(self.path), earned)
        self.assertEqual(workshop.Workshop(self.game).badges, earned)

        self.frame()
        with patch.object(workshop, "write_progress", wraps=workshop.write_progress) as save:
            self.click(tower.T0.center)
            self.click(tower.TICK.center)
            self.assertTrue(board.done)
            self.assertEqual(board.q, 2)  # Same old Q0=0, but the low bit now holds.
            self.click(signal_deck.RESET.center)
            fresh = y.board
            self.assertIsNot(fresh, board)
            self.key(pg.K_a)
            self.click(tower.TICK.center)
            self.assertEqual((fresh.q, fresh.done), (0, False))
            self.assertIsNone(y.started)
            self.frame()
            self.key(pg.K_t)
            self.assertEqual(fresh.q, 0)
            save.assert_not_called()
        self.assertEqual(workshop.read_badges(self.path), earned)

    def test_keyboard_countup_restarts_after_edits_and_resumes_partial_progress(self):
        y = self.arrive()
        deck = self.game.deck
        deck_state = deck.stage, deck.board.inputs, deck.board.draft, deck.board.active, deck.board.q
        self.key(pg.K_KP5)
        board = y.board
        self.assertIsInstance(board, tower.Tower)
        self.frame(.04)
        self.assertEqual(self.route.app.transition.scene, ("fpga", TOWER))
        self.key(pg.K_a)
        self.tick_rows(board, (1, 0))  # T1 at 0 can only alternate these two stops.
        self.key(pg.K_b)
        self.tick_rows(board, (3, 0))  # T1 at 1 keeps flipping both bits together.
        self.key(pg.K_b)
        self.assertEqual(board.q, 0)
        self.tick_rows(board, (1, 2))

        self.key(pg.K_a)
        self.key(pg.K_a)  # Restoring the setting does not restore the old streak.
        self.assertEqual(board.q, 2)
        self.tick_rows(board, (3, 0))
        self.assertFalse(board.done)
        self.assertFalse(self.path.exists())
        self.key(pg.K_ESCAPE)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_t)
        self.assertEqual((y.page, board.q), ("yard", 0))
        self.frame()
        self.click(workshop_yard.STOPS[TOWER_STOP].center)
        self.assertIs(y.board, board)
        self.click(tower.TICK.center)
        self.assertEqual(board.q, 0)
        self.frame()
        self.key(pg.K_t)
        self.assertEqual((board.q, board.done), (1, False))
        self.key(pg.K_t)
        self.assertEqual((board.q, board.done), (2, True))
        self.assertEqual(workshop.read_badges(self.path), {TOWER})

        self.key(pg.K_KP_ENTER)
        self.assertEqual(y.page, TOWER)
        self.frame()
        self.key(pg.K_KP_ENTER)
        self.assertEqual(y.page, "fpga.firefly")
        self.frame()
        self.key(pg.K_ESCAPE)
        self.assertEqual(y.page, "yard")
        self.frame()
        self.key(pg.K_ESCAPE)
        self.frame()
        self.assertEqual((deck.stage, deck.board.inputs, deck.board.draft, deck.board.active, deck.board.q),
                         deck_state)
        self.assertFalse(self.game.path.exists())

    def test_the_clock_hand_moves_only_in_motion_mode_and_both_views_settle_together(self):
        y = self.arrive()
        self.key(pg.K_5)
        self.frame(.5)
        patch_area = self.game.c.screen.subsurface((210, 296, 126, 126))

        def pixels():
            return pg.image.tobytes(patch_area, "RGB")

        settled = []
        for steady in (False, True):
            self.game.c.reduced_motion = self.route.app.settings["reduced_motion"] = steady
            self.key(pg.K_r)
            self.frame(.5)
            self.key(pg.K_a)
            self.key(pg.K_t)
            self.frame(.16)
            mid = pixels()
            self.frame(.5)
            settled.append(pixels())
            self.assertEqual(y.board.q, 1)
            self.assertEqual(mid == settled[-1], steady)
        self.assertEqual(*settled)
