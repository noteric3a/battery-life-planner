"""Keep Pip's retry lesson tied to real checks and the live rule."""

import unittest

from battery_quest.island import deck_board, signal_deck
from tests.island import test_signal_deck as play

pg = play.pg


class PipRetry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.SignalDeckPlay.setUpClass()
        cls.addClassCleanup(play.SignalDeckPlay.doClassCleanups)

    def open_deck(self, steady):
        player = play.SignalDeckPlay()
        self.addCleanup(player.doCleanups)
        player.setUp()
        self.baseline = player.open_from_map(pointer=steady, steady=steady)
        player.freeze_light(2)
        return player, player.deck

    def test_real_check_draft_and_load_have_distinct_poses_and_keep_the_recorded_edge(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                player, deck = self.open_deck(steady)
                player.choose(1)
                player.edit(1)
                player.load()
                player.tick()
                sample = deck.last_capture
                self.assertEqual(sample, (1, 0, 1))
                player.key(pg.K_c)
                player.frame(0)
                self.assertEqual(deck.advice()[:2], ("inspect", 1))
                self.assertIn("A is 0 and B is 1. Now reads 1.", deck.advice()[2][0])
                area = pg.Rect(302, deck_board.EDITS[1].centery - 26, 55, 52)
                image = player.player.surface.subsurface(area)
                first = pg.image.tobytes(image, "RGB")
                player.frame(.31)
                self.assertEqual(first == pg.image.tobytes(image, "RGB"), steady)
                player.frame(.46)
                settled = pg.image.tobytes(image, "RGB")
                player.key(pg.K_h)
                player.frame(0)
                self.assertEqual(settled, pg.image.tobytes(image, "RGB"))

                player.edit(1)
                self.assertEqual(deck.advice()[:2], ("draft", "load"))
                self.assertIn("Draft says 0", deck.advice()[2][0])
                self.assertIn("Now still reads 1", deck.advice()[2][0])
                player.load()
                self.assertEqual(deck.advice()[:2], ("loaded", "check"))
                self.assertIn("Now reads 0", deck.advice()[2][0])
                self.assertNotIn(1, deck.board.tested)
                player.check(1)
                self.assertEqual(deck.advice()[:2], ("cheer", "switch"))
                self.assertEqual((deck.board.live, deck.board.q, deck.last_capture), (0, 1, sample))
                self.assertEqual(deck.retry_rows, set())
                player.use(signal_deck.BACK, pg.K_ESCAPE)
                self.assertEqual(player.map_state(), self.baseline)

    def test_multiple_misses_follow_the_checked_rows_independently(self):
        player, deck = self.open_deck(False)
        player.edit(1)
        player.load()
        player.check(1)
        player.check(3)
        self.assertEqual(deck.retry_rows, {1, 3})
        player.edit(1)
        self.assertEqual(deck.advice()[:2], ("think", "load"))
        player.edit(3)
        self.assertEqual(deck.advice()[:2], ("draft", "load"))
        player.load()
        self.assertEqual(deck.advice()[:2], ("loaded", "check"))
        player.choose(1)
        self.assertEqual(deck.advice()[:2], ("loaded", "check"))
        player.check(1)
        self.assertEqual(deck.retry_rows, {3})
        player.choose(3)
        self.assertEqual(deck.advice()[:2], ("loaded", "check"))
        player.check(3)
        self.assertEqual(deck.retry_rows, set())
        self.assertEqual(deck.board.matched(deck.target), {1, 3})


if __name__ == "__main__":
    unittest.main()
