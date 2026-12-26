"""Keep the two rising edges that matter when the live graph scrolls away."""

from copy import deepcopy
from unittest import TestCase

from battery_quest.island import deck_board, signal_deck
from battery_quest.island.fpga_logic import Board, PulseEdge, PulseTrial
from tests.island import test_signal_deck as play

pg = play.pg


class PulseHistory(TestCase):
    def test_only_real_ticks_count_even_with_retries_and_live_experiments(self):
        for row in (1, 2, 3):
            board = Board(active=0b1110)
            trial = PulseTrial()

            def tick():
                board.tick()
                trial.observe("Tick", board)

            def select(value):
                for bit in (0, 1):
                    if (value ^ board.inputs) & (2 >> bit):
                        board.flip(bit)
                        trial.observe("AB"[bit], board)

            select(row)
            select(0)
            tick()
            self.assertIsNone(trial.caught)
            select(row)
            tick()
            expected = PulseEdge(row, 1, 0, 1)
            self.assertEqual(trial.caught, expected)
            for _ in range(8):
                tick()
            select(0)
            tick()
            select(2)
            tick()  # Accidentally catch another pulse.
            self.assertIsNone(trial.missed)
            select(0)
            tick()
            select(3)
            select(0)
            for _ in range(8):
                tick()
            self.assertEqual(trial.phase, "won")
            self.assertFalse(any(sample[2] for sample in trial.samples))
            select(1)
            tick()
            self.assertEqual((trial.caught, trial.missed), (expected, PulseEdge(0, 0, 0, 0)))


class ComparePulsePlay(TestCase):
    @classmethod
    def setUpClass(cls):
        play.SignalDeckPlay.setUpClass()
        cls.addClassCleanup(play.SignalDeckPlay.doClassCleanups)

    def test_compare_requires_the_visible_win_and_returns_to_live_controls(self):
        for pointer in (False, True):
            p = play.SignalDeckPlay()
            self.addCleanup(p.doCleanups)
            p.setUp()
            before = p.open_from_map(pointer=pointer, steady=pointer)
            d = p.deck
            d.stage = 4
            d.restart()
            p.frame()
            p.key(pg.K_v)
            self.assertIsNone(d.pair_at)
            for key in (pg.K_a, pg.K_t, pg.K_a, pg.K_t, pg.K_b, pg.K_b, pg.K_t, pg.K_v):
                p.key(key)
            self.assertTrue(d.done)
            self.assertIsNone(d.pair_at)
            p.frame()
            trial, board = deepcopy(d.trial), deepcopy(d.board)
            p.use(deck_board.COMPARE, pg.K_v)
            self.assertIsNotNone(d.pair_at)
            self.assertEqual((d.trial, d.board), (trial, board))
            p.use(deck_board.COMPARE, pg.K_v)
            self.assertIsNone(d.pair_at)
            p.use(deck_board.COMPARE, pg.K_v)
            p.choose(2)
            self.assertIsNone(d.pair_at)
            self.assertEqual((d.board.live, d.board.q), (1, 0))
            p.use(deck_board.COMPARE, pg.K_v)
            p.tick()
            self.assertEqual((d.pair_at, d.board.q), (None, 1))
            self.assertEqual(d.trial.caught, trial.caught)
            p.use(signal_deck.RESET, pg.K_r)
            self.assertEqual(d.trial, PulseTrial())
            self.assertNotIn(deck_board.COMPARE, [r for r, _ in p.game.c.targets])
            p.use(signal_deck.BACK, pg.K_ESCAPE)
            self.assertEqual(p.map_state(), before)
