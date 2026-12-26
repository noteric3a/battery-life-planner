"""Play both routes through the sixth Signal Yard station and its badge save."""

import json
import unittest
from unittest.mock import patch

from battery_quest.island import signal_deck, workshop, workshop_firefly as firefly, workshop_yard
from tests.island import test_fpga_entry as entry

pg = entry.pg
STOP = 5
BADGE = "fpga.firefly"
OLDER_BADGES = {"fpga.swap-edge", "fpga.counter-four", "fpga.digit-decoder", "fpga.parcel-shift", "fpga.clock-tower"}
ALL_CASES = {(inputs, q) for inputs in range(4) for q in range(2)}


class FireflyJourney(unittest.TestCase):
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
        self.game.c.reduced_motion = self.route.app.settings["reduced_motion"] = steady
        self.frame(.5)
        self.key(pg.K_f)
        self.frame()
        self.click(signal_deck.WORKSHOP.center)
        self.frame()
        yard = self.game.deck.workshop
        self.assertEqual(yard.page, "yard")
        return yard

    def tick(self, board, inputs, before, after, *, pointer=False):
        self.assertEqual(board.q, before)
        for weight, rect, key in ((2, firefly.J, pg.K_j), (1, firefly.K, pg.K_k)):
            if (board.inputs ^ inputs) & weight:
                if pointer:
                    self.click(rect.center)
                else:
                    self.key(key)
        seen = dict(board.seen)
        self.assertEqual((board.inputs, board.q), (inputs, before))
        if pointer:
            self.click(firefly.TICK.center)
        else:
            self.key(pg.K_t)
        self.assertEqual((board.q, board.seen), (after, seen | {(inputs, before): after}))

    def test_pointer_route_keeps_legacy_badges_and_reset_leaves_the_tower_intact(self):
        legacy = OLDER_BADGES | {"fpga.future-station"}
        original = json.dumps({"version": 1, "badges": sorted(legacy)}).encode()
        self.path.write_bytes(original)
        yard = self.arrive(steady=True)
        self.assertEqual(yard.focus, STOP)
        self.assertEqual(self.path.read_bytes(), original)

        self.click(workshop_yard.STOPS[4].center)
        self.frame()
        tower = yard.board
        self.key(pg.K_a)
        self.key(pg.K_t)
        self.assertEqual(tower.q, 1)
        self.key(pg.K_ESCAPE)
        self.frame()
        self.click(workshop_yard.HOUSES[STOP].center)
        board = yard.board
        self.assertIsInstance(board, firefly.Firefly)
        self.assertEqual(yard.page, BADGE)
        self.key(pg.K_j)
        self.key(pg.K_k)
        self.key(pg.K_t)
        self.click(firefly.TICK.center)
        self.key(pg.K_ESCAPE)
        self.assertEqual((yard.page, board.inputs, board.q, board.seen), (BADGE, 0, 0, {}))
        self.frame()

        self.tick(board, 0, 0, 0, pointer=True)
        self.tick(board, 0, 0, 0, pointer=True)  # Repeating hold records one case.
        self.assertEqual(board.seen, {(0, 0): 0})
        for state in ((1, 0, 0), (2, 0, 1), (0, 1, 1), (2, 1, 1), (1, 1, 0), (3, 0, 1)):
            self.tick(board, *state, pointer=True)
        self.assertFalse(board.done)
        self.assertEqual(self.path.read_bytes(), original)
        with patch.object(workshop, "write_progress", wraps=workshop.write_progress) as save:
            self.tick(board, 3, 1, 0, pointer=True)
            self.assertTrue(board.done)
            self.assertEqual(set(board.seen), ALL_CASES)
            self.frame()
            self.tick(board, 2, 0, 1, pointer=True)
            self.assertTrue(board.done)
            self.key(pg.K_r)
            self.key(pg.K_j)
            self.click(firefly.TICK.center)
            save.assert_called_once()
        self.assertIsNot(yard.board, board)
        self.assertEqual((yard.board.inputs, yard.board.q, yard.board.seen, yard.board.done), (0, 0, {}, False))
        self.assertIs(yard.boards["fpga.clock-tower"], tower)
        self.assertEqual(tower.q, 1)
        self.assertEqual(workshop.read_badges(self.path), legacy | {BADGE})
        self.assertEqual(workshop.Workshop(self.game).badges, legacy | {BADGE})

    def test_keyboard_route_survives_settings_and_retries_the_single_new_badge(self):
        yard = self.arrive()
        deck = self.game.deck
        deck_state = deck.stage, deck.board.inputs, deck.board.draft, deck.board.active, deck.board.q
        self.assertEqual(yard.focus, 0)
        self.key(pg.K_LEFT)
        self.assertEqual(yard.focus, STOP)
        self.key(pg.K_KP6)
        self.frame()
        self.assertEqual(self.route.app.transition.scene, ("fpga", BADGE))
        board = yard.board
        self.tick(board, 2, 0, 1)
        self.frame()
        saved = board.inputs, board.q, dict(board.seen)
        self.key(pg.K_F10)
        self.frame()
        self.assertTrue(self.route.app.settings_open)
        self.key(pg.K_ESCAPE)
        self.key(pg.K_k)
        self.key(pg.K_t)
        self.click(firefly.TICK.center)
        self.assertFalse(self.route.app.settings_open)
        self.assertEqual((board.inputs, board.q, board.seen), saved)
        self.frame()
        self.key(pg.K_t, mod=pg.KMOD_CTRL)
        self.key(pg.K_k, repeat=True)
        self.assertEqual((board.inputs, board.q, board.seen), saved)

        self.key(pg.K_ESCAPE)
        self.key(pg.K_t)
        self.frame()
        self.assertEqual(yard.page, "yard")
        self.click(workshop_yard.STOPS[STOP].center)
        self.frame()
        self.assertIs(yard.board, board)
        self.assertEqual((board.inputs, board.q, board.seen), saved)
        for state in ((0, 1, 1), (3, 1, 0), (0, 0, 0), (3, 0, 1), (2, 1, 1), (1, 1, 0)):
            self.tick(board, *state)
        self.assertFalse(board.done)
        self.assertFalse(self.path.exists())
        with patch.object(workshop, "write_progress", return_value=False) as save:
            self.tick(board, 1, 0, 0)
            save.assert_called_once()
        self.assertTrue(board.done)
        self.assertEqual(set(board.seen), ALL_CASES)
        self.assertTrue(yard.unsaved)
        self.assertEqual(yard.badges, {BADGE})
        self.key(pg.K_RETURN)  # The Yard action is still absent from the last frame.
        self.assertEqual(yard.page, BADGE)
        self.frame()
        self.click(workshop.RETRY.center)
        self.assertFalse(yard.unsaved)
        self.assertEqual(workshop.read_badges(self.path), {BADGE})
        self.key(pg.K_RETURN)
        self.frame()
        self.assertEqual(yard.page, "yard")
        self.key(pg.K_ESCAPE)
        self.frame()
        self.assertEqual((deck.stage, deck.board.inputs, deck.board.draft, deck.board.active, deck.board.q), deck_state)
        self.assertFalse(self.game.path.exists())
