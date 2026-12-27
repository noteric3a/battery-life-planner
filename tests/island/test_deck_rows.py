"""Selecting an FPGA lookup row is a shortcut for the switches only."""

from unittest import TestCase
from unittest.mock import patch

from battery_quest.common.console import GOLD
from battery_quest.island import deck_board as ui, deck_guide, signal_deck
from tests.island import test_signal_deck as play

pg = play.pg


class SelectRows(TestCase):
    @classmethod
    def setUpClass(cls):
        play.SignalDeckPlay.setUpClass()
        cls.addClassCleanup(play.SignalDeckPlay.doClassCleanups)

    def open(self, steady=False):
        p = play.SignalDeckPlay()
        self.addCleanup(p.doCleanups)
        p.setUp()
        p.open_from_map(pointer=True, steady=steady)
        return p

    def test_every_loaded_rule_reads_the_selected_pair_and_keeps_the_last_sample(self):
        p = self.open()
        p.freeze_light(1)
        d, b = p.deck, p.deck.board
        for mask in range(16):
            for i in range(4):
                if (mask ^ b.draft) & (1 << i):
                    p.key(pg.K_1 + i)
            p.key(pg.K_l)
            self.assertEqual(b.active, mask)
            p.key(pg.K_t)
            p.key(pg.K_c)
            prior = b.q, d.last_capture, b.tested.copy(), d.retry_rows.copy()
            for row in (1, 2, 0, 3):
                with self.subTest(rule=mask, row=row):
                    p.player.click(ui.PAIRS[row].center)
                    self.assertEqual((b.inputs, b.live), (row, (mask >> row) & 1))
                    self.assertEqual((b.active, b.draft), (mask, mask))
                    self.assertEqual((b.q, d.last_capture, b.tested, d.retry_rows), prior)

    def test_pair_draft_gap_dirty_check_and_repair(self):
        for steady in (False, True):
            p = self.open(steady)
            before = p.map_state()
            d = p.deck
            p.player.click(ui.WIDE_PAIRS[1 + steady].center)
            p.tick()
            p.player.click(ui.WIDE_PAIRS[0].center)
            self.assertTrue(d.done)
            p.next_mission(1)
            p.edit(1, 3)
            p.load()
            p.check(1)
            p.tick()
            p.key(pg.K_v)
            p.frame()
            self.assertTrue(d.mark_sample)
            p.player.click(ui.EDITS[1].center)
            self.assertTrue(d.board.dirty)
            for row in (3, 0, 2, 1):
                pair = ui.PAIRS[row]
                p.player.click((pair.right - 1, pair.centery))
                p.player.click((pair.right + 4, pair.centery))
                p.player.click(ui.CHECK.center)
                self.assertIn("still in Draft", d.advice()[2][0])
                self.assertEqual((d.board.inputs, d.board.draft, d.board.active), (row, 8, 10))
                self.assertEqual((d.board.tested, d.retry_rows), ({1}, {1}))
                self.assertEqual((d.last_capture, d.board.q), ((1, 0, 1), 1))
            p.load()
            self.assertEqual((d.board.live, d.board.q), (0, 1))
            self.assertTrue(d.mark_sample)
            self.assertFalse(d.board.tested)
            for row in ((0, 3, 2, 1) if steady else (3, 2, 1, 0)):
                p.player.click(ui.PAIRS[row].center)
                self.assertFalse(d.done)
                p.key(pg.K_c)
            self.assertTrue(d.done)
            self.assertFalse(d.retry_rows)
            p.use(signal_deck.BACK, pg.K_ESCAPE)
            self.assertEqual(p.map_state(), before)

    def test_load_marks_and_clears_only_checks_for_changed_values(self):
        for steady in (False, True):
            p = self.open(steady)
            p.freeze_light(1)
            d, b = p.deck, p.deck.board
            p.edit(0)
            p.load()
            p.check(0)
            p.tick()
            p.check(1)
            p.check(2)
            p.edit(3)
            for row, line in ((0, "Load keeps this X."), (1, "Load keeps this checkmark."),
                              (3, "This row is unchecked.")):
                p.check(row)
                self.assertTrue(d.advice()[2][0].startswith(line))
                self.assertEqual(b.tested, {0, 1, 2})
            self.assertFalse(b.checks_to_clear)
            p.edit(0, 1)
            p.check(0)
            self.assertTrue(d.advice()[2][0].startswith("The X is for the chip."))
            p.check(1)
            self.assertTrue(d.advice()[2][0].startswith("The checkmark is for the chip."))
            self.assertEqual(b.checks_to_clear, {0, 1})

            def gold_corner(row):
                return p.game.c.screen.get_at((714, ui.EDITS[row].centery - 12)) == pg.Color(GOLD)

            self.assertTrue(gold_corner(0))
            self.assertTrue(gold_corner(1))
            self.assertFalse(gold_corner(2))
            self.assertFalse(gold_corner(3))
            p.edit(1)
            self.assertFalse(gold_corner(1))
            p.key(pg.K_l)
            p.frame(.04)
            self.assertEqual((b.tested, d.cleared_checks), ({1, 2}, {0}))
            self.assertEqual(gold_corner(0), not steady)
            p.frame(.4)
            self.assertFalse(gold_corner(0))
            self.assertEqual((d.last_capture, b.q), ((0, 0, 1), 1))
            self.assertEqual(b.matched(d.target), {1, 2})
            p.check(3)
            p.check(0)
            self.assertTrue(d.done)

    def test_row_steps_follow_real_switches_and_never_write_the_timing_plot(self):
        p = self.open()
        d = p.deck
        p.key(pg.K_UP, repeat=True)
        p.key(pg.K_UP, mod=pg.KMOD_CTRL)
        self.assertEqual(d.board.inputs, 0)
        p.key(pg.K_UP)
        self.assertEqual(d.board.inputs, 3)
        p.player.click(ui.DOWN.center)
        self.assertEqual(d.board.inputs, 0)
        for key in (pg.K_a, pg.K_DOWN, pg.K_DOWN, pg.K_UP, pg.K_t, pg.K_DOWN):
            p.key(key)
        self.assertEqual((d.last_capture, d.board.inputs, d.board.q), ((3, 0, 1), 0, 1))
        self.assertTrue(d.done)
        p.frame()
        p.key(pg.K_RETURN)
        p.key(pg.K_UP)
        self.assertEqual(d.board.inputs, 0)
        d.stage = 4
        d.restart()
        p.frame()
        for rect in (*ui.PAIRS, *ui.WIDE_PAIRS, ui.UP, ui.DOWN):
            self.assertFalse(any(rect.colliderect(box) for box, _ in p.game.c.targets))
            p.player.click(rect.center)
        p.key(pg.K_DOWN)
        p.key(pg.K_UP)
        self.assertEqual(d.trial.samples, [("Start", 0, 0)])
        self.assertEqual((d.board.inputs, d.board.q), (0, 0))

    def test_reset_waits_for_paint_before_either_input_can_change_the_circuit(self):
        for pointer in (False, True):
            p = self.open(pointer)
            d = p.deck
            d.stage = 4
            d.restart()
            p.frame()
            p.miss_pulse(1, 2)
            if pointer:
                p.player.click(signal_deck.RESET.center)
            else:
                p.key(pg.K_r)
            p.key(pg.K_a)
            p.key(pg.K_t)
            p.game.c.hit(ui.SWITCHES[1].center)
            p.game.c.hit(ui.TICK.center)
            self.assertEqual((d.board.inputs, d.board.q), (0, 0))
            self.assertEqual(d.trial.samples, [("Start", 0, 0)])
            p.frame()
            p.key(pg.K_a)
            p.key(pg.K_t)
            self.assertEqual(d.trial.samples[-2:], [("A", 1, 0), ("Tick", 1, 1)])

    def test_pips_pair_and_both_live_paths_match_the_loaded_row(self):
        for steady in (False, True):
            p = self.open(steady)
            p.key(pg.K_UP)
            with (patch.object(deck_guide, "show_pair", wraps=deck_guide.show_pair) as pose,
                  patch.object(ui, "center", wraps=ui.center) as labels,
                  patch.object(ui, "moving_bit", wraps=ui.moving_bit) as pulse):
                p.frame(.36)
            self.assertEqual(pose.call_args.args[1], 3)
            values = [call.args[1] for call in labels.call_args_list]
            self.assertIn("D = 1", values)
            self.assertIn("Q = 0", values)
            paths = [(call.args[1][-1], call.args[2]) for call in pulse.call_args_list]
            if steady:
                self.assertEqual(paths, [])
            else:
                self.assertIn(((1077, 254), 1), paths)
                self.assertIn(((929, 408), 1), paths)
            self.assertIsNone(p.deck.last_capture)
