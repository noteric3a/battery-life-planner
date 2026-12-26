"""Follow actual clock samples on the Signal Deck without changing the circuit."""

import unittest
from unittest.mock import patch

from battery_quest.common.console import font
from battery_quest.island import deck_board, signal_deck
from battery_quest.island.campaign import FPGA_MAP
from tests.island import test_signal_deck as play

pg = play.pg


class DeckSample(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.SignalDeckPlay.setUpClass()
        cls.addClassCleanup(play.SignalDeckPlay.doClassCleanups)

    def setUp(self):
        self.player = play.SignalDeckPlay()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()

    def receipt(self):
        with patch.object(deck_board, "center", wraps=deck_board.center) as printed:
            self.player.frame()
        return [(label, font(size).size(label)[0]) for _, label, pos, size, *_ in
                (call.args for call in printed.call_args_list) if deck_board.SAMPLE.collidepoint(pos)]

    def test_first_paint_and_both_inputs_mark_the_old_row_without_editing(self):
        p = self.player
        for steady in (False, True):
            with self.subTest(steady=steady):
                epoch = p.open_from_map(pointer=steady, steady=steady)
                d = p.deck
                p.choose(2 if steady else 1)
                row = d.board.inputs
                p.key(pg.K_t)
                p.key(pg.K_v)
                self.assertEqual(d.last_capture, (row, 0, 1))
                self.assertFalse(d.mark_sample)
                p.frame()
                p.choose(0)
                before = d.board.inputs, d.board.live, d.board.q, d.board.tested.copy()
                if steady:
                    p.player.click(deck_board.SAMPLE.center)
                else:
                    p.key(pg.K_v)
                marker = pg.Rect(741, deck_board.EDITS[row].centery - 24, 8, 48)

                def sample(delay):
                    p.frame(delay)
                    return pg.image.tobytes(p.game.c.screen.subsurface(marker), "RGB")

                self.assertEqual(sample(.045) == sample(.37), steady)
                self.assertTrue(d.mark_sample)
                labels = self.receipt()
                a, b = divmod(row, 2)
                self.assertIn(f"A{a} B{b} at Tick  ·  Q 0 to 1", [label for label, _ in labels])
                self.assertTrue(all(width <= deck_board.SAMPLE.w - 16 for _, width in labels))
                self.assertEqual((d.board.inputs, d.board.live, d.board.q, d.board.tested), before)
                p.use(signal_deck.BACK, pg.K_ESCAPE)
                self.assertEqual(p.map_state(), epoch)
                p.use(FPGA_MAP, pg.K_f)
                self.assertTrue(d.mark_sample)
                p.use(signal_deck.RESET, pg.K_r)
                self.assertIsNone(d.last_capture)
                self.assertFalse(d.mark_sample)
                p.use(signal_deck.BACK, pg.K_ESCAPE)

    def test_replacing_a_wrong_program_preserves_its_old_sample_until_tick(self):
        p = self.player
        p.open_from_map(pointer=False)
        p.freeze_light(1)
        d = p.deck
        p.edit(1)
        p.load()
        p.check(1)
        self.assertNotIn(1, d.board.matched(d.target))
        p.tick()
        p.key(pg.K_v)
        p.edit(1, 3)
        p.load()
        self.assertEqual((d.board.live, d.board.q), (0, 1))
        self.assertEqual(d.last_capture, (1, 0, 1))
        self.assertTrue(d.mark_sample)
        self.assertEqual(d.board.tested, set())
        p.choose(2)
        p.tick()
        self.assertEqual(d.last_capture, (2, 1, 0))
        self.assertTrue(d.mark_sample)
