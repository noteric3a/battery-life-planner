"""Read the enlarged Testbench case without editing any live switches or memory."""

import unittest
from unittest.mock import patch

from battery_quest.island import island_table as table
from tests.island import test_table_keys as play

pg = play.pg


class FocusedCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        play.TestbenchKeys.setUpClass()
        cls.addClassCleanup(play.TestbenchKeys.doClassCleanups)

    def setUp(self):
        self.player = play.TestbenchKeys()
        self.addCleanup(self.player.doCleanups)
        self.player.setUp()
        self.g = self.player.g
        self.key, self.click = self.player.key, self.player.click

    def drawn(self, seconds=.24):
        with (
            patch.object(table, "center", wraps=table.center) as words,
            patch.object(table, "case_values", wraps=table.case_values) as values,
        ):
            self.player.paint(seconds)
        labels = [str(args[1]) for args, _ in words.call_args_list if table.CASE_PANEL.collidepoint(args[2])]
        pairs = {args[2]: (args[3], args[4]) for args, _ in values.call_args_list}
        return labels, pairs

    def test_focus_compares_old_and_next_bits_without_changing_the_live_row(self):
        for steady in (False, True):
            with self.subTest(steady=steady):
                self.player.build_board(steady=steady)
                self.click(play.BENCH)
                labels, pairs = self.drawn()
                self.assertIn("Live row", labels)
                self.assertEqual(pairs["Stored before Tick"], (("Q1", "Q0"), ("0", "0")))
                self.key(pg.K_1)
                labels, pairs = self.drawn()
                self.assertIn("Case 9", labels)
                self.assertEqual(pairs["Your next bits"], (("D1", "D0"), ("0", "1")))
                before = self.g.snapshot(), self.g.bits.copy(), self.g.hints, self.g.stage
                self.key(pg.K_UP)
                labels, pairs = self.drawn()
                self.assertIn("Preview only", labels)
                self.assertIn("Case 8", labels)
                self.assertEqual(pairs["Switches"], (("A", "B"), ("0", "1")))
                self.assertEqual(pairs["Stored before Tick"], (("Q1", "Q0"), ("1", "1")))
                self.assertEqual(pairs["Your next bits"], (("D1", "D0"), ("1", "1")))
                self.assertEqual(pairs["Your next bits"], pairs["Goal next bits"])
                self.assertEqual((self.g.snapshot(), self.g.bits, self.g.hints, self.g.stage), before)

                self.key(pg.K_SPACE)
                labels, pairs = self.drawn(.15)
                if not steady:
                    self.assertTrue(self.g.testing)
                    self.assertFalse(pairs)
                    labels, pairs = self.drawn(6)
                self.assertIn("Live row", labels)
                self.assertEqual(pairs["Your next bits"][1], ("0", "1"))

    def test_lamp_mismatch_remains_traceable_when_the_clock_bits_match(self):
        self.player.build_board(swapped=True)
        self.click(play.BENCH)
        self.drawn()
        self.key(pg.K_DOWN)
        labels, pairs = self.drawn()
        self.assertIn("Lamp result differs", labels)
        self.assertEqual(pairs["Your next bits"], pairs["Goal next bits"])
        before = self.g.bits.copy()
        self.key(pg.K_KP_ENTER)
        self.assertEqual(self.g.marked_case.inputs, "0001")
        self.assertEqual(self.g.bits, before)
        self.click(play.BENCH)
        labels, _ = self.drawn()
        self.assertIn("Picked case", labels)
        self.assertIn("Case 2", labels)

    def test_open_d_stays_unknown_and_does_not_masquerade_as_a_clock_value(self):
        self.player.build_board(steady=True, missing_d=True)
        self.click(play.BENCH)
        with patch.object(table, "clock_wave", wraps=table.clock_wave) as edge:
            labels, pairs = self.drawn()
        edge.assert_not_called()
        self.assertIn("Unknown signal", labels)
        self.assertIn("Tick waits", labels)
        self.assertEqual(pairs["Your next bits"][1][-1], "?")
        self.assertEqual(pairs["Goal next bits"][1][-1], "0")

    def test_crossed_data_shows_the_previous_sample_after_a_real_tick(self):
        plans = list(play.BUILDS)
        plans[play.LEVEL] = plans[play.LEVEL].replace("X D0", "X D1").replace("Y D1", "Y D0")
        with patch.object(play, "BUILDS", plans):
            self.player.build_board()
        self.click(play.BENCH)
        self.player.paint()
        self.key(pg.K_1)
        self.key(pg.K_t)
        self.assertEqual(self.g.live.inputs, "1010")
        self.assertEqual(self.g.missed_tick.inputs, "1000")
        labels, pairs = self.drawn()
        self.assertIn("Last tick", labels)
        self.assertIn("Saved bits differ", labels)
        self.assertEqual(pairs["Stored before Tick"][1], ("0", "0"))
        self.assertEqual(pairs["D at last tick"][1], ("1", "0"))
        self.assertEqual(pairs["Goal at tick"][1], ("0", "1"))

    def test_live_pulse_never_runs_on_a_preview_or_in_steady_motion(self):
        def card_after(delay):
            self.player.paint(delay)
            return pg.image.tobytes(self.g.c.screen.subsurface(table.CASE_PANEL), "RGB")

        for steady in (False, True):
            with self.subTest(steady=steady):
                self.player.build_board(steady=steady)
                self.click(play.BENCH)
                self.player.paint()
                self.key(pg.K_1)
                self.key(pg.K_t)
                self.assertEqual(self.g.live.inputs, "1001")
                self.assertEqual(card_after(.08) == card_after(.89), steady)
                self.key(pg.K_UP)
                self.key(pg.K_t)
                self.assertEqual((self.g.test_focus, self.g.live.inputs), (8, "1010"))
                self.assertEqual(card_after(.08), card_after(.89))
