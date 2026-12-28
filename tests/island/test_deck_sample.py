"""Follow actual clock samples on the Signal Deck without changing the circuit."""

import unittest
from unittest.mock import patch

from battery_quest.common.console import font
from battery_quest.island import deck_board, deck_guide, signal_deck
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

    def test_compare_uses_actual_bits_even_before_check_and_after_load(self):
        p = self.player
        p.open_from_map(pointer=False)
        p.freeze_light(1)
        d = p.deck
        p.edit(2, 3)
        p.load()
        p.choose(2)
        p.tick()
        p.key(pg.K_SPACE)
        p.use(deck_board.SAMPLE, pg.K_v)
        self.assertIn("These match", deck_guide.comparison_line(d.last_capture, d.board))
        self.assertTrue(d.revealed)
        self.assertFalse(d.comparison_revealed)
        p.key(pg.K_SPACE)
        self.assertTrue(d.comparison_revealed)
        p.use(deck_board.SAMPLE, pg.K_v)
        self.assertTrue(d.revealed)
        p.choose(3)
        p.use(deck_board.SAMPLE, pg.K_v)
        self.assertIn("same light", deck_guide.comparison_line(d.last_capture, d.board))
        p.choose(2)
        p.edit(2)
        self.assertIsNone(d.sample_at)
        p.load()
        with patch.object(deck_guide, "_pair", wraps=deck_guide._pair) as pair:
            p.frame(.08)
        self.assertEqual([call.args[2:5] for call in pair.call_args_list], [("At Tick", 2, 1), ("Now", 2, 0)])
        self.assertIn("new rule", deck_guide.comparison_line(d.last_capture, d.board))
        self.assertFalse(d.comparison_revealed)
        p.use(signal_deck.HELP, pg.K_h)
        self.assertIsNone(d.sample_at)
        self.assertTrue(d.mark_sample)
        self.assertEqual((d.help_page, d.board.tested, d.board.q), (2, set(), 1))

    def test_an_old_bubble_cannot_finish_the_next_line_before_its_first_frame(self):
        p = self.player
        p.open_from_map(pointer=False)
        p.choose(1)
        p.tick()
        d = p.deck
        for comparing in (True, False):
            p.key(pg.K_v)
            self.assertEqual(d.sample_at is not None, comparing)
            # The regular click helper would paint the new bubble first.
            for kind in (pg.MOUSEBUTTONDOWN, pg.MOUSEBUTTONUP):
                p.app.event(pg.event.Event(kind, pos=(500, 628), button=1))
            self.assertFalse(d.revealed or d.comparison_revealed)
            p.frame(.06)
        p.player.click((500, 628))
        self.assertTrue(d.revealed)
        p.key(pg.K_v)
        p.frame(.06)
        p.player.click((500, 628))
        self.assertTrue(d.comparison_revealed)

    def test_completed_launch_separates_an_old_sample_from_the_loaded_rule(self):
        p = self.player
        baseline = p.open_from_map(pointer=True)
        p.freeze_light(1)
        for bits in ((3,), (1, 2)):
            p.edit(*bits)
            p.load()
            for row in range(4):
                p.check(row)
            p.next_mission(p.deck.stage + 1)

        d, b = p.deck, p.deck.board
        p.edit(2)
        p.load()
        for row in (1, 3, 0, 2):
            p.check(row)
        p.tick()
        p.choose(3)
        self.assertTrue(d.done)
        self.assertEqual((b.live, b.q, d.last_capture), (0, 1, (2, 0, 1)))

        p.use(deck_board.SAMPLE, pg.K_v)
        p.edit(3)
        p.load()
        self.assertTrue(d.mark_sample)
        self.assertIsNone(d.sample_at)
        self.assertEqual((b.live, b.q, d.last_capture), (1, 1, (2, 0, 1)))
        label, width = self.receipt()[0]
        self.assertEqual(label, "Before Load  ·  Q 0 to 1")
        self.assertLessEqual(width, deck_board.SAMPLE.w - 16)
        p.check(3)
        self.assertIn("This row missed. Now is 1", d.advice()[2][0])
        p.use(deck_board.SAMPLE, pg.K_v)
        with patch.object(deck_guide, "comparison_line", wraps=deck_guide.comparison_line) as line:
            p.use(deck_board.SAMPLE, pg.K_v)
        self.assertTrue(line.call_args.kwargs["before_load"])
        self.assertEqual(deck_guide.comparison_line(*line.call_args.args, **line.call_args.kwargs),
                         "Last Tick came before Load. Saved reads 1.")

        p.edit(3)
        p.load()
        p.check(3)
        self.assertTrue(d.done and d.verified)
        self.assertEqual((b.live, b.q, d.last_capture), (0, 1, (2, 0, 1)))
        self.assertIn("Saved is 1 from before Load", d.advice()[2][0])
        p.tick()
        self.assertEqual((b.live, b.q, d.last_capture), (0, 0, (3, 1, 0)))
        self.assertIn("Saved now reads 0", d.advice()[2][0])
        self.assertEqual(self.receipt()[0][0], "A1 B1 at Tick  ·  Q 1 to 0")
        p.use(signal_deck.BACK, pg.K_ESCAPE)
        self.assertEqual(p.map_state(), baseline)

    def test_comparison_lenses_and_arrows_settle_immediately_in_reduced_motion(self):
        p = self.player
        for steady in (True, False):
            p.open_from_map(pointer=True, steady=steady)
            p.choose(1)
            p.tick()
            p.choose(0)
            d = p.deck
            self.assertIn("switches moved", deck_guide.comparison_line(d.last_capture, d.board))
            p.player.click(deck_board.SAMPLE.center)
            p.key(pg.K_SPACE)

            def frame(delay):
                p.frame(delay)
                return pg.image.tobytes(p.game.c.screen.subsurface((84, 598, 870, 136)), "RGB")

            self.assertEqual(frame(.06) == frame(.42), steady)
            self.assertTrue(d.done)
            if steady:
                p.use(signal_deck.RESET, pg.K_r)
                p.use(signal_deck.BACK, pg.K_ESCAPE)
            else:
                p.next_mission(1)
            self.assertIsNone(d.sample_at)
